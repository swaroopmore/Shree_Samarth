import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.schemas.admissions import EnquiryCreate, EnquiryReceipt
from app.services.admissions import save_enquiry

router = APIRouter(prefix="/api/v1/admissions", tags=["Admissions"])


def require_gateway(x_admissions_key: Annotated[str | None, Header()] = None) -> None:
    expected = settings.ADMISSIONS_GATEWAY_KEY.get_secret_value()
    if len(expected) < 32 or expected.startswith("GENERATE_LOCALLY"):
        raise HTTPException(503, "Enquiries are temporarily unavailable.")
    if not secrets.compare_digest(x_admissions_key or "", expected):
        raise HTTPException(403, "Use the academy website to submit an enquiry.")


@router.post(
    "/enquiries",
    response_model=EnquiryReceipt,
    status_code=201,
    dependencies=[Depends(require_gateway)],
)
def create_enquiry(
    payload: EnquiryCreate, response: Response, db: Annotated[Session, Depends(get_db)]
):
    response.headers["Cache-Control"] = "no-store"
    try:
        enquiry = save_enquiry(db, payload)
        return EnquiryReceipt(reference=enquiry.reference)
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            503, "We could not save your enquiry. Please retry with the same form."
        ) from None
