from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import csrf_staff, current_staff, require_staff_gateway
from app.core.config import settings
from app.core.database import get_db
from app.models import Role, User
from app.models.academy import AcademyEvent, Batch, Branch, Player, Season
from app.models.admissions import utc_now
from app.schemas.academy import (
    BatchCreate,
    BatchUpdate,
    BranchCreate,
    BranchUpdate,
    PlayerCreate,
    PlayerSearch,
    PlayerUpdate,
    RoleConfirmation,
    SeasonCreate,
    SeasonUpdate,
)
from app.services.academy import (
    batch_info,
    branch_info,
    event,
    locked,
    player_info,
    register_player,
    replace_batch_details,
    search_players,
    season_info,
    validate_assignment,
    version,
)

router = APIRouter(
    prefix="/api/v1/staff/academy",
    tags=["Academy management"],
    dependencies=[Depends(require_staff_gateway)],
)


def admin(staff: Annotated[tuple, Depends(csrf_staff)]):
    if "admin" not in {role.name for role in staff[0].roles}:
        raise HTTPException(403, "Only academy admins can perform this action.")
    return staff


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "That code is already in use or a related record changed."
        ) from None


@router.get("/overview")
def overview(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(current_staff)],
):
    coaches = db.scalars(
        select(User)
        .join(User.roles)
        .where(Role.name == "coach")
        .order_by(User.username)
        .limit(500)
    )
    return {
        "branches": [
            branch_info(item)
            for item in db.scalars(select(Branch).order_by(Branch.id).limit(500))
        ],
        "seasons": [
            season_info(item)
            for item in db.scalars(
                select(Season).order_by(Season.cutoff_date.desc()).limit(500)
            )
        ],
        "batches": [
            batch_info(db, item)
            for item in db.scalars(select(Batch).order_by(Batch.id.desc()).limit(500))
        ],
        "coaches": [
            {"id": item.id, "username": item.username, "is_active": item.is_active}
            for item in coaches
        ],
        "player_id_format": f"{settings.PLAYER_ID_PREFIX}-<registration year>-<sequence, at least {settings.PLAYER_ID_MIN_DIGITS} digits>",
        "schedule_timezone": "Asia/Kolkata",
    }


@router.post("/branches", status_code=201)
def create_branch(
    payload: BranchCreate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    if db.scalar(select(Branch.id).where(Branch.code == payload.code)):
        raise HTTPException(409, "Branch code already exists.")
    item = Branch(**payload.model_dump())
    db.add(item)
    db.flush()
    event(db, staff[0], "branch", item.id, "created", {"code": item.code})
    commit(db)
    return branch_info(item)


@router.patch("/branches/{identity}")
def update_branch(
    identity: int,
    payload: BranchUpdate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    item = locked(db, Branch, identity)
    version(item, payload.version)
    for key, value in payload.model_dump(exclude={"version"}).items():
        setattr(item, key, value)
    item.version += 1
    event(db, staff[0], "branch", item.id, "updated", payload.model_dump(mode="json"))
    commit(db)
    return branch_info(item)


@router.post("/seasons", status_code=201)
def create_season(
    payload: SeasonCreate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    if db.scalar(select(Season.id).where(Season.code == payload.code)):
        raise HTTPException(409, "Season code already exists.")
    item = Season(**payload.model_dump())
    db.add(item)
    db.flush()
    event(db, staff[0], "season", item.id, "created", payload.model_dump(mode="json"))
    commit(db)
    return season_info(item)


@router.patch("/seasons/{identity}")
def update_season(
    identity: int,
    payload: SeasonUpdate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    item = locked(db, Season, identity)
    version(item, payload.version)
    if item.cutoff_date != payload.cutoff_date and db.scalar(
        select(Player.id)
        .join(Batch, Player.batch_id == Batch.id)
        .where(Batch.season_id == identity)
        .limit(1)
        .with_for_update(read=True)
    ):
        raise HTTPException(
            409,
            "A season cut-off used by registered players cannot be rewritten. Create a new season.",
        )
    for key, value in payload.model_dump(exclude={"version"}).items():
        setattr(item, key, value)
    item.version += 1
    event(db, staff[0], "season", item.id, "updated", payload.model_dump(mode="json"))
    commit(db)
    return season_info(item)


@router.post("/batches", status_code=201)
def create_batch(
    payload: BatchCreate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    branch = locked(db, Branch, payload.branch_id)
    season = locked(db, Season, payload.season_id)
    if not branch.is_active or not season.is_active:
        raise HTTPException(422, "Use an active branch and season.")
    if db.scalar(select(Batch.id).where(Batch.code == payload.code)):
        raise HTTPException(409, "Batch code already exists.")
    item = Batch(**payload.model_dump(exclude={"coach_ids", "schedule"}))
    db.add(item)
    db.flush()
    replace_batch_details(db, item, payload)
    event(db, staff[0], "batch", item.id, "created", payload.model_dump(mode="json"))
    commit(db)
    return batch_info(db, item)


@router.patch("/batches/{identity}")
def update_batch(
    identity: int,
    payload: BatchUpdate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    existing = db.get(Batch, identity)
    if not existing:
        raise HTTPException(404, "Batch not found.")
    locked(db, Branch, existing.branch_id)
    item = locked(db, Batch, identity)
    locked(db, Season, item.season_id)
    version(item, payload.version)
    replace_batch_details(db, item, payload)
    item.version += 1
    event(db, staff[0], "batch", item.id, "updated", payload.model_dump(mode="json"))
    commit(db)
    return batch_info(db, item)


@router.post("/players")
def register(
    payload: PlayerCreate,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    item, created = register_player(db, payload, staff[0])
    response.status_code = 201 if created else 200
    return player_info(db, item, detailed=True)


@router.post("/players/search")
def directory(
    payload: PlayerSearch,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(csrf_staff)],
):
    return search_players(db, payload)


@router.get("/players/{identity}")
def player(
    identity: int,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(current_staff)],
):
    item = db.get(Player, identity)
    if not item:
        raise HTTPException(404, "Player not found.")
    return player_info(db, item, detailed=True)


@router.get("/players/{identity}/history")
def history(
    identity: int,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(current_staff)],
    before: Annotated[int | None, Query(ge=1)] = None,
):
    if not db.get(Player, identity):
        raise HTTPException(404, "Player not found.")
    filters = [AcademyEvent.entity_type == "player", AcademyEvent.entity_id == identity]
    if before:
        filters.append(AcademyEvent.id < before)
    rows = list(
        db.scalars(
            select(AcademyEvent)
            .where(*filters)
            .order_by(AcademyEvent.id.desc())
            .limit(51)
        )
    )
    more = len(rows) > 50
    rows = rows[:50]
    return {
        "items": [
            {
                "id": item.id,
                "actor": item.actor,
                "actor_user_id": item.actor_user_id,
                "action": item.action,
                "details": item.details,
                "created_at": item.created_at.isoformat(),
            }
            for item in rows
        ],
        "before": rows[-1].id if more else None,
    }


@router.patch("/players/{identity}")
def update_player(
    identity: int,
    payload: PlayerUpdate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(admin)],
):
    item = locked(db, Player, identity)
    version(item, payload.version)
    if payload.date_of_birth > item.registration_date:
        raise HTTPException(422, "Date of birth cannot be after registration.")
    changed_assignment = (payload.branch_id, payload.batch_id) != (
        item.branch_id,
        item.batch_id,
    ) or (item.status == "inactive" and payload.status == "active")
    validate_assignment(
        db,
        payload.date_of_birth,
        payload.branch_id,
        payload.batch_id,
        require_active=changed_assignment,
    )
    changes = {}
    for key, value in payload.model_dump().items():
        if key == "version":
            continue
        old = getattr(item, key)
        if old != value:
            changes[key] = (
                {"before": old, "after": value}
                if key
                in (
                    "branch_id",
                    "batch_id",
                    "status",
                    "declared_role",
                    "batting_style",
                    "bowling_style",
                )
                else {"changed": True}
            )
            setattr(item, key, value)
    item.version += 1
    item.updated_at = utc_now()
    if "status" in changes and item.status == "inactive" and item.user_id:
        from app.services.player_accounts import revoke, revoke_invitations

        revoke(db, item.user_id)
        revoke_invitations(db, item.id)
    event(db, staff[0], "player", item.id, "profile_updated", changes)
    commit(db)
    return player_info(db, item, detailed=True)


@router.post("/players/{identity}/role")
def confirm_role(
    identity: int,
    payload: RoleConfirmation,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(csrf_staff)],
):
    item = locked(db, Player, identity)
    version(item, payload.version)
    old = item.coach_confirmed_role
    item.coach_confirmed_role = payload.coach_confirmed_role
    item.version += 1
    item.updated_at = utc_now()
    event(
        db,
        staff[0],
        "player",
        item.id,
        "role_confirmed",
        {"coach_confirmed_role": {"before": old, "after": item.coach_confirmed_role}},
    )
    commit(db)
    return player_info(db, item, detailed=True)
