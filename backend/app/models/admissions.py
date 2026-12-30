"""Enquiries are independent of registered players and user accounts."""

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class AdmissionEnquiry(Base):
    __tablename__ = "admission_enquiries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('new','contacted','trial_scheduled','trial_completed','closed')",
            name="ck_enquiry_status",
        ),
        Index("ix_enquiry_status_created", "status", "created_at"),
    )

    reference: Mapped[str] = mapped_column(String(36), primary_key=True)
    submission_key: Mapped[str] = mapped_column(String(36), unique=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    contact_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(20))
    preferred_branch: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    consent_version: Mapped[str] = mapped_column(String(32), default="enquiry-v1")
    consent_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    status: Mapped[str] = mapped_column(String(24), default="new")
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class EnquiryEvent(Base):
    __tablename__ = "enquiry_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    enquiry_reference: Mapped[str] = mapped_column(
        ForeignKey("admission_enquiries.reference", ondelete="CASCADE"), index=True
    )
    actor: Mapped[str] = mapped_column(String(100))
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    previous_status: Mapped[str | None] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class EnquiryRateBucket(Base):
    __tablename__ = "enquiry_rate_buckets"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window: Mapped[int] = mapped_column(primary_key=True)
    count: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
