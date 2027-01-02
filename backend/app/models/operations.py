"""Daily attendance and monthly fee status registers; no payment processing."""

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.admissions import utc_now


class Attendance(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint(
            "player_id", "attendance_date", name="uq_attendance_player_date"
        ),
        CheckConstraint(
            "status IN ('present','absent','excused')", name="ck_attendance_status"
        ),
        Index(
            "ix_attendance_date_branch_batch",
            "attendance_date",
            "branch_id",
            "batch_id",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT")
    )
    attendance_date: Mapped[date] = mapped_column(Date)
    branch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_branches.id", ondelete="RESTRICT")
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_batches.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(16))
    previous_status: Mapped[str | None] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_by_name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class MonthlyFee(Base):
    __tablename__ = "monthly_fee_records"
    __table_args__ = (
        UniqueConstraint("player_id", "year", "month", name="uq_fee_player_month"),
        CheckConstraint("status IN ('paid','pending')", name="ck_fee_status"),
        CheckConstraint(
            "month >= 1 AND month <= 12 AND year >= 1900 AND year <= 9999",
            name="ck_fee_period",
        ),
        Index("ix_fee_period_branch_batch", "year", "month", "branch_id", "batch_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT")
    )
    year: Mapped[int]
    month: Mapped[int]
    branch_id: Mapped[int] = mapped_column(
        ForeignKey("academy_branches.id", ondelete="RESTRICT")
    )
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("academy_batches.id", ondelete="RESTRICT")
    )
    cutoff_date: Mapped[date | None] = mapped_column(Date)
    age_at_cutoff: Mapped[int | None]
    playing_role: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16))
    previous_status: Mapped[str | None] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(default=1)
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_by_name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class FeeCoach(Base):
    __tablename__ = "fee_coach_snapshots"
    fee_id: Mapped[int] = mapped_column(
        ForeignKey("monthly_fee_records.id", ondelete="CASCADE"), primary_key=True
    )
    coach_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )


class RegisterEvent(Base):
    __tablename__ = "register_events"
    __table_args__ = (
        CheckConstraint(
            "register_kind IN ('attendance','fees')", name="ck_register_event_kind"
        ),
        Index("ix_register_event_record", "register_kind", "record_id", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    register_kind: Mapped[str] = mapped_column(String(16))
    record_id: Mapped[int]
    request_key: Mapped[str] = mapped_column(String(36), unique=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    actor: Mapped[str] = mapped_column(String(50))
    previous_status: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(500))
    version: Mapped[int]
    context: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
