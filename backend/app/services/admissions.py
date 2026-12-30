import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.admissions import AdmissionEnquiry, EnquiryEvent, EnquiryRateBucket
from app.schemas.admissions import EnquiryCreate

WINDOW_SECONDS = 900


def take_rate_slot(db: Session, label: str, limit: int, now: int) -> None:
    """Persistent, atomic counters work across API workers; no raw contacts in keys."""
    key = hmac.new(
        settings.ADMISSIONS_GATEWAY_KEY.get_secret_value().encode(),
        label.encode(),
        hashlib.sha256,
    ).hexdigest()
    window = now // WINDOW_SECONDS
    expires = datetime.fromtimestamp((window + 1) * WINDOW_SECONDS, UTC).replace(
        tzinfo=None
    )
    values = {"key": key, "window": window, "count": 0, "expires_at": expires}
    if db.get_bind().dialect.name == "mysql":
        # Acquire an exclusive lock directly. An INSERT catching duplicate-key
        # errors can acquire shared locks that deadlock during the later UPDATE.
        db.execute(
            mysql_insert(EnquiryRateBucket)
            .values(**values)
            .on_duplicate_key_update(count=EnquiryRateBucket.count)
        )
    else:
        # SQLite is used only by the isolated test suite.
        db.execute(
            sqlite_insert(EnquiryRateBucket).values(**values).on_conflict_do_nothing()
        )
    result = db.execute(
        update(EnquiryRateBucket)
        .where(
            EnquiryRateBucket.key == key,
            EnquiryRateBucket.window == window,
            EnquiryRateBucket.count < limit,
        )
        .values(count=EnquiryRateBucket.count + 1)
    )
    if result.rowcount != 1:
        raise HTTPException(
            429,
            "Too many enquiries. Please try again later.",
            headers={"Retry-After": str(WINDOW_SECONDS - now % WINDOW_SECONDS)},
        )


def save_enquiry(db: Session, payload: EnquiryCreate) -> AdmissionEnquiry:
    values = payload.model_dump(
        mode="json", exclude={"submission_key", "website", "adult_contact_consent"}
    )
    values["email"] = str(values["email"]).lower()
    canonical = json.dumps(values, sort_keys=True, ensure_ascii=False)
    payload_hash = hashlib.sha256(canonical.encode()).hexdigest()
    submission_key = str(payload.submission_key)

    def existing_receipt() -> AdmissionEnquiry | None:
        existing = db.scalar(
            select(AdmissionEnquiry).where(
                AdmissionEnquiry.submission_key == submission_key
            )
        )
        if existing and existing.payload_hash != payload_hash:
            raise HTTPException(
                409, "This submission reference was already used. Start a new enquiry."
            )
        return existing

    existing = existing_receipt()
    if existing:
        return existing

    now = int(time.time())
    # Expired counter cleanup belongs in the operator command, not this write
    # transaction: range deletes can introduce MySQL next-key lock contention.
    take_rate_slot(db, "all-enquiries", 120, now)
    take_rate_slot(db, f"email:{values['email']}", 3, now)
    enquiry = AdmissionEnquiry(
        reference=str(uuid4()),
        submission_key=submission_key,
        payload_hash=payload_hash,
        **values,
    )
    try:
        # Isolate a duplicate key race without discarding independently acquired counters.
        with db.begin_nested():
            db.add(enquiry)
            db.flush()
            db.add(
                EnquiryEvent(
                    enquiry_reference=enquiry.reference,
                    actor="public-enquiry",
                    previous_status=None,
                    status="new",
                    note="Adult contact consent recorded: enquiry-v1",
                )
            )
            db.flush()
        db.commit()
        return enquiry
    except IntegrityError:
        db.rollback()
        existing = existing_receipt()
        if existing:
            return existing
        raise
