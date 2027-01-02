import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access, require_auth_config, same_digest
from app.models import StaffSession, User
from app.models.admissions import utc_now
from app.schemas.auth import LoginInput, RefreshInput, RevokeInput
from app.services.auth import (
    audit,
    enquiries_allowed,
    login,
    refresh_session,
    staff_allowed,
    user_info,
)


def require_staff_gateway(x_staff_key: Annotated[str | None, Header()] = None):
    require_auth_config()
    if not secrets.compare_digest(
        x_staff_key or "", settings.STAFF_GATEWAY_KEY.get_secret_value()
    ):
        raise HTTPException(403, "Use the staff portal.")


router = APIRouter(
    prefix="/api/v1/staff/auth",
    tags=["Staff authentication"],
    dependencies=[Depends(require_staff_gateway)],
)


def current_staff(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
):
    if (
        not authorization
        or not authorization.startswith("Bearer ")
        or len(authorization) > 4096
    ):
        raise HTTPException(401, "Please sign in.")
    claims = decode_access(authorization[7:])
    session = db.get(StaffSession, claims["sid"])
    if (
        not session
        or session.realm != "staff"
        or session.revoked_at
        or session.expires_at <= utc_now()
        or str(session.user_id) != claims["sub"]
    ):
        raise HTTPException(401, "Please sign in again.")
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Please sign in again.")
    if not staff_allowed(user):
        raise HTTPException(403, "Staff access is not enabled for this account.")
    return user, session


def csrf_staff(
    staff: Annotated[tuple, Depends(current_staff)],
    x_csrf_token: Annotated[str | None, Header()] = None,
):
    if not x_csrf_token or not same_digest(x_csrf_token, staff[1].csrf_hash):
        raise HTTPException(403, "The session security check failed. Reload and retry.")
    return staff


def enquiry_staff(staff: Annotated[tuple, Depends(current_staff)]):
    if not enquiries_allowed(staff[0]):
        raise HTTPException(
            403, "Staff enquiry access is not enabled for this account."
        )
    return staff


@router.post("/login")
def sign_in(payload: LoginInput, db: Annotated[Session, Depends(get_db)]):
    return login(db, payload.username, payload.password)


@router.post("/refresh")
def renew(
    payload: RefreshInput,
    db: Annotated[Session, Depends(get_db)],
    x_csrf_token: Annotated[str | None, Header()] = None,
):
    return refresh_session(db, payload.refresh_token, x_csrf_token or "")


@router.post("/logout")
def sign_out(
    payload: RefreshInput,
    db: Annotated[Session, Depends(get_db)],
    x_csrf_token: Annotated[str | None, Header()] = None,
):
    return refresh_session(db, payload.refresh_token, x_csrf_token or "", logout=True)


@router.get("/me")
def me(staff: Annotated[tuple, Depends(current_staff)]):
    return user_info(staff[0])


@router.get("/sessions")
def sessions(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(current_staff)],
):
    rows = db.scalars(
        select(StaffSession)
        .where(
            StaffSession.user_id == staff[0].id,
            StaffSession.realm == "staff",
            StaffSession.revoked_at.is_(None),
            StaffSession.expires_at > utc_now(),
        )
        .order_by(StaffSession.created_at.desc())
    )
    return [
        {
            "id": row.id,
            "created_at": row.created_at.isoformat(),
            "expires_at": row.expires_at.isoformat(),
            "current": row.id == staff[1].id,
        }
        for row in rows
    ]


@router.post("/sessions/revoke")
def revoke(
    payload: RevokeInput,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(csrf_staff)],
):
    query = (
        select(StaffSession)
        .where(
            StaffSession.user_id == staff[0].id,
            StaffSession.realm == "staff",
            StaffSession.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if payload.session_id:
        query = query.where(StaffSession.id == str(payload.session_id))
    rows = list(db.scalars(query))
    if payload.session_id and not rows:
        raise HTTPException(404, "Session not found.")
    revoked_current = False
    for row in rows:
        row.revoked_at = utc_now()
        revoked_current |= row.id == staff[1].id
        audit(db, staff[0].id, row.id, "session_revoked")
    db.commit()
    return {"message": "Selected sessions revoked.", "signed_out": revoked_current}
