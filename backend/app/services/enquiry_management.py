from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admissions import AdmissionEnquiry, EnquiryEvent, utc_now

STATUSES = ("new", "contacted", "trial_scheduled", "trial_completed", "closed")


class EnquiryConflict(ValueError):
    pass


def update_status(
    db: Session,
    reference: str,
    status: str,
    actor: str,
    note: str,
    actor_user_id: int | None = None,
    expected_version: int | None = None,
):
    enquiry = db.scalar(
        select(AdmissionEnquiry)
        .where(AdmissionEnquiry.reference == reference)
        .with_for_update()
    )
    if enquiry is None:
        raise LookupError("Enquiry not found")
    if expected_version is not None and expected_version != enquiry.version:
        raise EnquiryConflict(
            "This enquiry changed. Reload its latest details before saving."
        )
    if (
        status not in STATUSES
        or not 2 <= len(actor.strip()) <= 100
        or not 3 <= len(note.strip()) <= 1000
    ):
        raise ValueError(
            "Use a valid status, operator name (2–100 characters) and note (3–1000 characters)"
        )
    db.add(
        EnquiryEvent(
            enquiry_reference=reference,
            actor=actor.strip(),
            actor_user_id=actor_user_id,
            previous_status=enquiry.status,
            status=status,
            note=note.strip(),
        )
    )
    enquiry.status = status
    enquiry.version += 1
    enquiry.updated_at = utc_now()
    db.commit()
    return enquiry
