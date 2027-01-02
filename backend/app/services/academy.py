import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User
from app.models.academy import (
    AcademyEvent,
    Batch,
    BatchSchedule,
    Branch,
    Player,
    PlayerNumber,
    Season,
    batch_coaches,
)


def age_at(dob, cutoff):
    return cutoff.year - dob.year - ((cutoff.month, cutoff.day) < (dob.month, dob.day))


def event(db, actor, kind, entity_id, action, details):
    db.add(
        AcademyEvent(
            entity_type=kind,
            entity_id=entity_id,
            actor_user_id=actor.id,
            actor=actor.username,
            action=action,
            details=details,
        )
    )


def locked(db, model, identity):
    item = db.scalar(
        select(model)
        .where(model.id == identity)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise HTTPException(404, "Record not found.")
    return item


def version(item, expected):
    if item.version != expected:
        raise HTTPException(409, "This record changed. Reload before saving.")


def branch_info(item):
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "address": item.address,
        "is_active": item.is_active,
        "version": item.version,
    }


def season_info(item):
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "cutoff_date": item.cutoff_date.isoformat(),
        "is_active": item.is_active,
        "version": item.version,
    }


def batch_info(db, item):
    schedules = db.scalars(
        select(BatchSchedule)
        .where(BatchSchedule.batch_id == item.id)
        .order_by(BatchSchedule.weekday, BatchSchedule.start_time)
    )
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "branch_id": item.branch_id,
        "season_id": item.season_id,
        "min_age": item.min_age,
        "max_age": item.max_age,
        "is_active": item.is_active,
        "version": item.version,
        "coach_ids": list(
            db.scalars(
                select(batch_coaches.c.coach_id).where(
                    batch_coaches.c.batch_id == item.id
                )
            )
        ),
        "schedule": [
            {
                "weekday": row.weekday,
                "start_time": row.start_time.strftime("%H:%M"),
                "end_time": row.end_time.strftime("%H:%M"),
            }
            for row in schedules
        ],
    }


def eligible(dob, batch, season):
    age = age_at(dob, season.cutoff_date)
    if (
        age < 0
        or (batch.min_age is not None and age < batch.min_age)
        or (batch.max_age is not None and age > batch.max_age)
    ):
        raise HTTPException(
            422,
            "The player's age at this season's cut-off does not fit the batch age range.",
        )
    return age


def validate_assignment(db, dob, branch_id, batch_id, require_active=True):
    branch = locked(db, Branch, branch_id)
    if require_active and not branch.is_active:
        raise HTTPException(422, "Choose an active branch.")
    if batch_id is None:
        return
    batch = locked(db, Batch, batch_id)
    season = locked(db, Season, batch.season_id)
    if batch.branch_id != branch_id:
        raise HTTPException(422, "The batch must belong to the player's branch.")
    if require_active and (not batch.is_active or not season.is_active):
        raise HTTPException(422, "Choose an active batch and season.")
    eligible(dob, batch, season)


def replace_batch_details(db, item, payload):
    for identity in payload.coach_ids:
        coach = db.get(User, identity)
        if (
            not coach
            or not coach.is_active
            or "coach" not in {role.name for role in coach.roles}
        ):
            raise HTTPException(422, "Assigned coaches must be active coach accounts.")
    for key in ("name", "min_age", "max_age", "is_active"):
        setattr(item, key, getattr(payload, key))
    season = db.get(Season, item.season_id)
    for dob in db.scalars(
        select(Player.date_of_birth)
        .where(Player.batch_id == item.id)
        .with_for_update(read=True)
    ):
        try:
            eligible(dob, item, season)
        except HTTPException:
            raise HTTPException(
                409,
                "The new age range would exclude an enrolled player. Reassign players first.",
            ) from None
    db.execute(delete(batch_coaches).where(batch_coaches.c.batch_id == item.id))
    db.execute(delete(BatchSchedule).where(BatchSchedule.batch_id == item.id))
    for identity in payload.coach_ids:
        db.execute(insert(batch_coaches).values(batch_id=item.id, coach_id=identity))
    for schedule in payload.schedule:
        db.add(BatchSchedule(batch_id=item.id, **schedule.model_dump()))


def player_info(db, item, detailed=False):
    batch = db.get(Batch, item.batch_id) if item.batch_id else None
    season = db.get(Season, batch.season_id) if batch else None
    result = {
        "id": item.id,
        "player_code": item.player_code,
        "full_name": item.full_name,
        "branch_id": item.branch_id,
        "batch_id": item.batch_id,
        "declared_role": item.declared_role,
        "coach_confirmed_role": item.coach_confirmed_role,
        "batting_style": item.batting_style,
        "bowling_style": item.bowling_style,
        "registration_date": item.registration_date.isoformat(),
        "status": item.status,
        "version": item.version,
        "age_at_cutoff": age_at(item.date_of_birth, season.cutoff_date)
        if season
        else None,
        "cutoff_date": season.cutoff_date.isoformat() if season else None,
    }
    if detailed:
        result.update(
            {
                "date_of_birth": item.date_of_birth.isoformat(),
                "contact_name": item.contact_name,
                "contact_email": item.contact_email,
                "contact_phone": item.contact_phone,
                "login_account_linked": item.user_id is not None,
            }
        )
    return result


def register_player(db: Session, payload, actor):
    raw = payload.model_dump(mode="json", exclude={"registration_key"})
    fingerprint = hashlib.sha256(
        json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    key = str(payload.registration_key)

    def existing():
        item = db.scalar(select(Player).where(Player.registration_key == key))
        if item and (
            item.registration_hash != fingerprint or item.created_by != actor.id
        ):
            raise HTTPException(
                409,
                "This registration key was already used. Reload or start a new registration.",
            )
        return item

    found = existing()
    if found:
        return found, False
    year = payload.registration_date.year
    values = {"year": year, "last_value": 0}
    if db.get_bind().dialect.name == "mysql":
        db.execute(
            mysql_insert(PlayerNumber)
            .values(**values)
            .on_duplicate_key_update(last_value=PlayerNumber.last_value)
        )
    else:
        db.execute(
            sqlite_insert(PlayerNumber).values(**values).on_conflict_do_nothing()
        )
    sequence = db.scalar(
        select(PlayerNumber).where(PlayerNumber.year == year).with_for_update()
    )
    validate_assignment(db, payload.date_of_birth, payload.branch_id, payload.batch_id)
    sequence.last_value += 1
    code = f"{settings.PLAYER_ID_PREFIX}-{year}-{sequence.last_value:0{settings.PLAYER_ID_MIN_DIGITS}d}"
    fields = payload.model_dump(exclude={"registration_key", "registration_authorized"})
    if fields["contact_email"]:
        fields["contact_email"] = str(fields["contact_email"]).lower()
    item = Player(
        **fields,
        player_code=code,
        registration_key=key,
        registration_hash=fingerprint,
        created_by=actor.id,
    )
    try:
        db.add(item)
        db.flush()
        event(
            db,
            actor,
            "player",
            item.id,
            "registered",
            {
                "player_code": code,
                "branch_id": item.branch_id,
                "batch_id": item.batch_id,
                "registration_authorized": True,
            },
        )
        db.commit()
        return item, True
    except IntegrityError:
        db.rollback()
        found = existing()
        if found:
            return found, False
        raise HTTPException(
            409, "A registration conflict occurred. Retry with the same form."
        ) from None


def search_players(db, payload):
    filters = []
    for field in ("branch_id", "batch_id", "status"):
        value = getattr(payload, field)
        if value is not None:
            filters.append(getattr(Player, field) == value)
    if payload.playing_role:
        filters.append(
            func.coalesce(Player.coach_confirmed_role, Player.declared_role)
            == payload.playing_role
        )
    if payload.q:
        filters.append(
            or_(
                Player.full_name.contains(payload.q, autoescape=True),
                Player.player_code.contains(payload.q, autoescape=True),
            )
        )
    total = db.scalar(select(func.count()).select_from(Player).where(*filters))
    rows = db.scalars(
        select(Player)
        .where(*filters)
        .order_by(Player.id.desc())
        .offset((payload.page - 1) * payload.limit)
        .limit(payload.limit)
    )
    return {
        "items": [player_info(db, item) for item in rows],
        "total": total,
        "page": payload.page,
        "limit": payload.limit,
    }
