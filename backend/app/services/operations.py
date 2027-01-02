import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.models.academy import Batch, Player, Season, batch_coaches
from app.models.admissions import utc_now
from app.models.operations import Attendance, FeeCoach, MonthlyFee, RegisterEvent
from app.services.academy import age_at, locked, validate_assignment


def model_for(kind):
    return Attendance if kind == "attendance" else MonthlyFee


def fingerprint(kind, identity, payload):
    raw = {
        "kind": kind,
        "identity": identity,
        "payload": payload.model_dump(mode="json", exclude={"request_key"}),
    }
    return hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()


def replay(db, kind, item, payload, actor, digest):
    prior = db.scalar(
        select(RegisterEvent)
        .where(RegisterEvent.request_key == str(payload.request_key))
        .with_for_update(read=True)
    )
    if (
        prior
        and prior.register_kind == kind
        and prior.record_id == item.id
        and prior.actor_user_id == actor.id
        and prior.payload_hash == digest
    ):
        return item
    raise HTTPException(
        409,
        "The record already exists or has changed. Refresh the register before correcting it.",
    )


def save_event(db, kind, item, payload, actor, digest):
    context = {
        "player_id": item.player_id,
        "branch_id": item.branch_id,
        "batch_id": item.batch_id,
    }
    if kind == "attendance":
        context["attendance_date"] = item.attendance_date.isoformat()
    else:
        context.update(
            year=item.year,
            month=item.month,
            age_at_cutoff=item.age_at_cutoff,
            cutoff_date=item.cutoff_date.isoformat() if item.cutoff_date else None,
            playing_role=item.playing_role,
        )
    db.add(
        RegisterEvent(
            register_kind=kind,
            record_id=item.id,
            request_key=str(payload.request_key),
            payload_hash=digest,
            actor_user_id=actor.id,
            actor=actor.username,
            previous_status=item.previous_status,
            status=item.status,
            reason=payload.reason,
            version=item.version,
            context=context,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "This request key or record is already in use. Refresh before retrying.",
        ) from None


def create(db, kind, payload, actor):
    # All register writers first lock the player, serializing creation/correction
    # for the same player without a missing-row gap-lock race in MySQL.
    player = locked(db, Player, payload.player_id)
    model = model_for(kind)
    filters = [model.player_id == player.id]
    if kind == "attendance":
        filters.append(model.attendance_date == payload.attendance_date)
    else:
        filters.extend([model.year == payload.year, model.month == payload.month])
    item = db.scalar(
        select(model)
        .where(*filters)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    digest = fingerprint(kind, None, payload)
    if item:
        return replay(db, kind, item, payload, actor, digest), False
    values = {
        "player_id": player.id,
        "branch_id": player.branch_id,
        "batch_id": player.batch_id,
        "status": payload.status,
        "previous_status": None,
        "version": 1,
        "updated_by": actor.id,
        "updated_by_name": actor.username,
    }
    if kind == "attendance":
        if player.status != "active" or not player.batch_id:
            raise HTTPException(
                422, "New attendance requires an active player with a batch assignment."
            )
        if (payload.branch_id, payload.batch_id) != (player.branch_id, player.batch_id):
            raise HTTPException(
                422,
                "Attendance must use the player's current branch and batch. Refresh the player selection.",
            )
        if payload.attendance_date < player.registration_date:
            raise HTTPException(
                422, "Attendance cannot precede the player's registration date."
            )
        validate_assignment(db, player.date_of_birth, player.branch_id, player.batch_id)
        values["attendance_date"] = payload.attendance_date
    else:
        if (payload.year, payload.month) < (
            player.registration_date.year,
            player.registration_date.month,
        ):
            raise HTTPException(
                422, "A fee period cannot precede the player's registration month."
            )
        batch = locked(db, Batch, player.batch_id) if player.batch_id else None
        season = locked(db, Season, batch.season_id) if batch else None
        values.update(
            year=payload.year,
            month=payload.month,
            cutoff_date=season.cutoff_date if season else None,
            age_at_cutoff=age_at(player.date_of_birth, season.cutoff_date)
            if season
            else None,
            playing_role=player.coach_confirmed_role or player.declared_role,
        )
    item = model(**values)
    db.add(item)
    db.flush()
    if kind == "fees" and player.batch_id:
        for coach_id in db.scalars(
            select(batch_coaches.c.coach_id)
            .where(batch_coaches.c.batch_id == player.batch_id)
            .with_for_update(read=True)
        ):
            db.add(FeeCoach(fee_id=item.id, coach_id=coach_id))
    save_event(db, kind, item, payload, actor, digest)
    return item, True


def correct(db, kind, identity, payload, actor):
    model = model_for(kind)
    found = db.get(model, identity)
    if not found:
        raise HTTPException(404, "Record not found.")
    locked(db, Player, found.player_id)
    item = locked(db, model, identity)
    digest = fingerprint(kind, identity, payload)
    if item.version != payload.version:
        return replay(db, kind, item, payload, actor, digest)
    if item.status == payload.status:
        raise HTTPException(422, "Choose a different status to record a correction.")
    item.previous_status = item.status
    item.status = payload.status
    item.version += 1
    item.updated_by = actor.id
    item.updated_by_name = actor.username
    item.updated_at = utc_now()
    save_event(db, kind, item, payload, actor, digest)
    return item


def info(db, kind, item):
    player = db.get(Player, item.player_id)
    result = {
        key: getattr(item, key)
        for key in (
            "id",
            "player_id",
            "branch_id",
            "batch_id",
            "status",
            "previous_status",
            "version",
            "updated_by",
            "updated_by_name",
        )
    }
    result.update(
        player_code=player.player_code,
        player_name=player.full_name,
        created_at=item.created_at.isoformat(),
        updated_at=item.updated_at.isoformat(),
    )
    if kind == "attendance":
        result["attendance_date"] = item.attendance_date.isoformat()
    else:
        result.update(
            year=item.year,
            month=item.month,
            age_at_cutoff=item.age_at_cutoff,
            cutoff_date=item.cutoff_date.isoformat() if item.cutoff_date else None,
            playing_role=item.playing_role,
            coach_ids=list(
                db.scalars(select(FeeCoach.coach_id).where(FeeCoach.fee_id == item.id))
            ),
        )
    return result


def search(db, kind, payload):
    model = model_for(kind)
    filters = []
    for field in ("branch_id", "batch_id", "status"):
        value = getattr(payload, field)
        if value is not None:
            filters.append(getattr(model, field) == value)
    if payload.q:
        filters.append(
            model.player_id.in_(
                select(Player.id).where(
                    or_(
                        Player.full_name.contains(payload.q, autoescape=True),
                        Player.player_code.contains(payload.q, autoescape=True),
                    )
                )
            )
        )
    if kind == "attendance":
        filters.extend(
            [
                model.attendance_date >= payload.date_from,
                model.attendance_date <= payload.date_to,
            ]
        )
        ordering = [model.attendance_date.desc(), model.id.desc()]
    else:
        filters.extend([model.year == payload.year, model.month == payload.month])
        if payload.playing_role:
            filters.append(model.playing_role == payload.playing_role)
        if payload.min_age is not None:
            filters.append(model.age_at_cutoff >= payload.min_age)
        if payload.max_age is not None:
            filters.append(model.age_at_cutoff <= payload.max_age)
        if payload.coach_id is not None:
            filters.append(
                model.id.in_(
                    select(FeeCoach.fee_id).where(FeeCoach.coach_id == payload.coach_id)
                )
            )
        ordering = [model.id.desc()]
    counts = dict(
        db.execute(
            select(model.status, func.count()).where(*filters).group_by(model.status)
        ).all()
    )
    total = sum(counts.values())
    rows = db.scalars(
        select(model)
        .where(*filters)
        .order_by(*ordering)
        .offset((payload.page - 1) * payload.limit)
        .limit(payload.limit)
    )
    return {
        "items": [info(db, kind, row) for row in rows],
        "total": total,
        "counts": counts,
        "page": payload.page,
        "limit": payload.limit,
    }


def history(db, kind, identity, before):
    if not db.get(model_for(kind), identity):
        raise HTTPException(404, "Record not found.")
    filters = [RegisterEvent.register_kind == kind, RegisterEvent.record_id == identity]
    if before:
        filters.append(RegisterEvent.id < before)
    rows = list(
        db.scalars(
            select(RegisterEvent)
            .where(*filters)
            .order_by(RegisterEvent.id.desc())
            .limit(51)
        )
    )
    more = len(rows) > 50
    rows = rows[:50]
    return {
        "items": [
            {
                "id": row.id,
                "actor": row.actor,
                "actor_user_id": row.actor_user_id,
                "previous_status": row.previous_status,
                "status": row.status,
                "reason": row.reason,
                "version": row.version,
                "context": row.context,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
        "before": rows[-1].id if more else None,
    }
