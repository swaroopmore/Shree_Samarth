from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.auth import csrf_staff, enquiry_staff, require_staff_gateway
from app.core.database import get_db
from app.models import AdmissionEnquiry, EnquiryEvent
from app.schemas.auth import EnquirySearch, EnquiryUpdate
from app.services.enquiry_management import EnquiryConflict, update_status

router = APIRouter(
    prefix="/api/v1/staff/enquiries",
    tags=["Staff enquiries"],
    dependencies=[Depends(require_staff_gateway), Depends(enquiry_staff)],
)


def summary(item):
    return {
        "reference": item.reference,
        "contact_name": item.contact_name,
        "preferred_branch": item.preferred_branch,
        "status": item.status,
        "version": item.version,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def details(db, item):
    events = db.scalars(
        select(EnquiryEvent)
        .where(EnquiryEvent.enquiry_reference == item.reference)
        .order_by(EnquiryEvent.id)
    )
    return {
        **summary(item),
        "email": item.email,
        "phone": item.phone,
        "message": item.message,
        "consent_version": item.consent_version,
        "consent_at": item.consent_at.isoformat(),
        "history": [
            {
                "id": event.id,
                "actor": event.actor,
                "actor_user_id": event.actor_user_id,
                "previous_status": event.previous_status,
                "status": event.status,
                "note": event.note,
                "created_at": event.created_at.isoformat(),
            }
            for event in events
        ],
    }


@router.get("")
def listing(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(enquiry_staff)],
    status: Literal["new", "contacted", "trial_scheduled", "trial_completed", "closed"]
    | None = None,
    branch: Literal["Jogging Track, Savedi", "Wadia Park", "Not sure yet"]
    | None = None,
    q: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    filters = []
    if status:
        filters.append(AdmissionEnquiry.status == status)
    if branch:
        filters.append(AdmissionEnquiry.preferred_branch == branch)
    if q.strip():
        filters.append(
            or_(
                AdmissionEnquiry.contact_name.contains(q.strip(), autoescape=True),
                AdmissionEnquiry.email.contains(q.strip(), autoescape=True),
                AdmissionEnquiry.reference.contains(q.strip(), autoescape=True),
            )
        )
    total = db.scalar(
        select(func.count()).select_from(AdmissionEnquiry).where(*filters)
    )
    rows = db.scalars(
        select(AdmissionEnquiry)
        .where(*filters)
        .order_by(AdmissionEnquiry.created_at.desc(), AdmissionEnquiry.reference)
        .offset((page - 1) * limit)
        .limit(limit)
    )
    return {
        "items": [summary(item) for item in rows],
        "total": total,
        "page": page,
        "limit": limit,
    }


@router.post("/search")
def search(
    payload: EnquirySearch,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(csrf_staff)],
):
    # Keep contact-name/email search terms out of browser and access-log URLs.
    return listing(
        db=db,
        staff=staff,
        status=payload.status,
        branch=payload.branch,
        q=payload.q,
        page=payload.page,
        limit=payload.limit,
    )


@router.get("/{reference}")
def detail(
    reference: UUID,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(enquiry_staff)],
):
    item = db.get(AdmissionEnquiry, str(reference))
    if not item:
        raise HTTPException(404, "Enquiry not found.")
    return details(db, item)


@router.patch("/{reference}")
def follow_up(
    reference: UUID,
    payload: EnquiryUpdate,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[tuple, Depends(csrf_staff)],
):
    try:
        item = update_status(
            db,
            str(reference),
            payload.status,
            staff[0].username,
            payload.note,
            actor_user_id=staff[0].id,
            expected_version=payload.version,
        )
        return details(db, item)
    except EnquiryConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except LookupError:
        raise HTTPException(404, "Enquiry not found.") from None
