from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import require_staff_gateway
from app.core.database import get_db
from app.core.security import (
    decode_access,
    password_hasher,
    same_digest,
    verify_password,
)
from app.models import StaffSession, User
from app.models.academy import Batch, Branch, Season
from app.models.admissions import utc_now
from app.models.operations import Attendance, MonthlyFee
from app.schemas.auth import LoginInput, RefreshInput, RevokeInput
from app.schemas.player_portal import ActivationInput, PasswordInput
from app.services.academy import batch_info, locked, player_info
from app.services.auth import audit, login, player_for, refresh_session, throttle_login
from app.services.player_accounts import activate
from app.services.player_accounts import revoke as revoke_all

router = APIRouter(
    prefix="/api/v1/player",
    tags=["Player portal"],
    dependencies=[Depends(require_staff_gateway)],
)
DB = Annotated[Session, Depends(get_db)]


def current_player(db: DB, authorization: Annotated[str | None, Header()] = None):
    if (
        not authorization
        or not authorization.startswith("Bearer ")
        or len(authorization) > 4096
    ):
        raise HTTPException(401, "Please sign in to the player portal.")
    claims = decode_access(authorization[7:], "player")
    session = db.get(StaffSession, claims["sid"])
    if (
        not session
        or session.realm != "player"
        or session.revoked_at
        or session.expires_at <= utc_now()
        or str(session.user_id) != claims["sub"]
    ):
        raise HTTPException(401, "Please sign in again.")
    user = db.get(User, session.user_id)
    player = player_for(db, user)
    if player is None:
        raise HTTPException(
            403, "Player portal access is not enabled for this account."
        )
    return user, session, player


PlayerAuth = Annotated[tuple, Depends(current_player)]


def csrf_player(auth: PlayerAuth, x_csrf_token: Annotated[str | None, Header()] = None):
    if not x_csrf_token or not same_digest(x_csrf_token, auth[1].csrf_hash):
        raise HTTPException(403, "The session security check failed. Reload and retry.")
    return auth


@router.post("/auth/login")
def sign_in(payload: LoginInput, db: DB):
    return login(db, payload.username, payload.password, realm="player")


@router.post("/auth/activate")
def activation(payload: ActivationInput, db: DB):
    return activate(db, payload)


@router.post("/auth/refresh")
def refresh(
    payload: RefreshInput, db: DB, x_csrf_token: Annotated[str | None, Header()] = None
):
    return refresh_session(
        db, payload.refresh_token, x_csrf_token or "", realm="player"
    )


@router.post("/auth/logout")
def logout(
    payload: RefreshInput, db: DB, x_csrf_token: Annotated[str | None, Header()] = None
):
    return refresh_session(
        db, payload.refresh_token, x_csrf_token or "", logout=True, realm="player"
    )


@router.get("/auth/me")
def me(auth: PlayerAuth):
    return {
        "username": auth[0].username,
        "player_code": auth[2].player_code,
        "full_name": auth[2].full_name,
    }


@router.get("/auth/sessions")
def sessions(db: DB, auth: PlayerAuth):
    rows = db.scalars(
        select(StaffSession)
        .where(
            StaffSession.user_id == auth[0].id,
            StaffSession.realm == "player",
            StaffSession.revoked_at.is_(None),
            StaffSession.expires_at > utc_now(),
        )
        .order_by(StaffSession.created_at.desc())
    )
    return [
        {
            "id": item.id,
            "created_at": item.created_at.isoformat(),
            "expires_at": item.expires_at.isoformat(),
            "current": item.id == auth[1].id,
        }
        for item in rows
    ]


@router.post("/auth/sessions/revoke")
def revoke_sessions(
    payload: RevokeInput, db: DB, auth: Annotated[tuple, Depends(csrf_player)]
):
    query = (
        select(StaffSession)
        .where(
            StaffSession.user_id == auth[0].id,
            StaffSession.realm == "player",
            StaffSession.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if payload.session_id:
        query = query.where(StaffSession.id == str(payload.session_id))
    rows = list(db.scalars(query))
    if payload.session_id and not rows:
        raise HTTPException(404, "Session not found.")
    for row in rows:
        row.revoked_at = utc_now()
        audit(db, auth[0].id, row.id, "player_session_revoked")
    db.commit()
    return {"signed_out": any(row.id == auth[1].id for row in rows)}


@router.post("/auth/password")
def password(
    payload: PasswordInput, db: DB, auth: Annotated[tuple, Depends(csrf_player)]
):
    throttle_login(db, f"player-password:{auth[0].username}")
    locked(db, type(auth[2]), auth[2].id)
    user = locked(db, User, auth[0].id)
    session = db.scalar(
        select(StaffSession)
        .where(StaffSession.id == auth[1].id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        not player_for(db, user)
        or session.revoked_at
        or session.expires_at <= utc_now()
    ):
        raise HTTPException(401, "Please sign in again.")
    if not verify_password(
        user.password_hash, payload.current_password.get_secret_value()
    ):
        audit(db, user.id, session.id, "player_password_change_failed")
        db.commit()
        raise HTTPException(400, "The current passphrase was not accepted.")
    user.password_hash = password_hasher.hash(payload.new_password.get_secret_value())
    revoke_all(db, user.id)
    audit(db, user.id, session.id, "player_password_changed")
    db.commit()
    return {"message": "Passphrase updated. Sign in again.", "signed_out": True}


@router.get("/profile")
def profile(db: DB, auth: PlayerAuth):
    player = auth[2]
    data = player_info(db, player, detailed=True)
    # Explicit projection: no user IDs, account permissions, staff audit, or notes.
    fields = (
        "player_code",
        "full_name",
        "date_of_birth",
        "contact_name",
        "contact_email",
        "contact_phone",
        "declared_role",
        "coach_confirmed_role",
        "batting_style",
        "bowling_style",
        "registration_date",
        "status",
        "age_at_cutoff",
        "cutoff_date",
    )
    result = {key: data[key] for key in fields}
    branch = db.get(Branch, player.branch_id)
    batch = db.get(Batch, player.batch_id) if player.batch_id else None
    season = db.get(Season, batch.season_id) if batch else None
    result.update(
        branch=branch.name,
        batch=batch.name if batch else None,
        season=season.name if season else None,
        schedule=batch_info(db, batch)["schedule"] if batch else [],
    )
    return result


def own_page(db, model, auth, filters, page, limit, order):
    # Scope is always derived from the authenticated link; never from request IDs.
    clauses = [model.player_id == auth[2].id, *filters]
    total = db.scalar(select(func.count()).select_from(model).where(*clauses))
    rows = db.scalars(
        select(model)
        .where(*clauses)
        .order_by(*order)
        .offset((page - 1) * limit)
        .limit(limit)
    )
    items = []
    for item in rows:
        branch = db.get(Branch, item.branch_id)
        batch = db.get(Batch, item.batch_id) if item.batch_id else None
        record = {
            "status": item.status,
            "branch": branch.name,
            "batch": batch.name if batch else None,
            "updated_at": item.updated_at.isoformat(),
        }
        if model is Attendance:
            record["date"] = item.attendance_date.isoformat()
        else:
            record.update(year=item.year, month=item.month)
        items.append(record)
    return {"items": items, "total": total, "page": page, "limit": limit}


@router.get("/attendance")
def own_attendance(
    db: DB,
    auth: PlayerAuth,
    date_from: date,
    date_to: date,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    if date_to < date_from or (date_to - date_from).days > 366:
        raise HTTPException(422, "Choose an ordered date range of at most 367 days.")
    return own_page(
        db,
        Attendance,
        auth,
        [
            Attendance.attendance_date >= date_from,
            Attendance.attendance_date <= date_to,
        ],
        page,
        limit,
        [Attendance.attendance_date.desc(), Attendance.id.desc()],
    )


@router.get("/fees")
def own_fees(
    db: DB,
    auth: PlayerAuth,
    year: Annotated[int, Query(ge=1900, le=9999)],
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    return own_page(
        db,
        MonthlyFee,
        auth,
        [MonthlyFee.year == year],
        page,
        limit,
        [MonthlyFee.month.desc(), MonthlyFee.id.desc()],
    )
