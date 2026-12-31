from datetime import date, datetime, time

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.admissions import utc_now

batch_coaches = Table(
    "batch_coaches",
    Base.metadata,
    Column(
        "batch_id",
        ForeignKey("academy_batches.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("coach_id", ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
)


class Branch(Base):
    __tablename__ = "academy_branches"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(default=1)


class Season(Base):
    __tablename__ = "academy_seasons"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    cutoff_date: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(default=1)


class Batch(Base):
    __tablename__ = "academy_batches"
    __table_args__ = (
        CheckConstraint("min_age IS NULL OR min_age >= 0", name="ck_batch_min_age"),
        CheckConstraint("max_age IS NULL OR max_age >= 0", name="ck_batch_max_age"),
        CheckConstraint(
            "min_age IS NULL OR max_age IS NULL OR min_age <= max_age",
            name="ck_batch_age_range",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    branch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_branches.id", ondelete="RESTRICT"), index=True
    )
    season_id: Mapped[int] = mapped_column(
        ForeignKey("academy_seasons.id", ondelete="RESTRICT"), index=True
    )
    min_age: Mapped[int | None]
    max_age: Mapped[int | None]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(default=1)


class BatchSchedule(Base):
    __tablename__ = "batch_schedules"
    __table_args__ = (
        UniqueConstraint("batch_id", "weekday", "start_time", name="uq_batch_schedule"),
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_schedule_weekday"),
        CheckConstraint("start_time < end_time", name="ck_schedule_time"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_batches.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int]
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class PlayerNumber(Base):
    __tablename__ = "player_number_sequences"
    year: Mapped[int] = mapped_column(primary_key=True)
    last_value: Mapped[int] = mapped_column(BigInteger, default=0)


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        CheckConstraint("status IN ('active','inactive')", name="ck_player_status"),
        Index("ix_player_branch_batch", "branch_id", "batch_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    player_code: Mapped[str] = mapped_column(String(42), unique=True)
    registration_key: Mapped[str] = mapped_column(String(36), unique=True)
    registration_hash: Mapped[str] = mapped_column(String(64))
    full_name: Mapped[str] = mapped_column(String(150))
    date_of_birth: Mapped[date] = mapped_column(Date)
    contact_name: Mapped[str] = mapped_column(String(100))
    contact_email: Mapped[str | None] = mapped_column(String(254))
    contact_phone: Mapped[str | None] = mapped_column(String(20))
    branch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_branches.id", ondelete="RESTRICT")
    )
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("academy_batches.id", ondelete="RESTRICT")
    )
    declared_role: Mapped[str] = mapped_column(String(24))
    coach_confirmed_role: Mapped[str | None] = mapped_column(String(24))
    batting_style: Mapped[str | None] = mapped_column(String(24))
    bowling_style: Mapped[str | None] = mapped_column(String(40))
    registration_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="active")
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class AcademyEvent(Base):
    __tablename__ = "academy_events"
    __table_args__ = (
        Index("ix_academy_event_entity", "entity_type", "entity_id", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(24))
    entity_id: Mapped[int]
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    actor: Mapped[str] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(48))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
