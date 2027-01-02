from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.auth import csrf_staff, current_staff, require_staff_gateway
from app.core.database import get_db
from app.schemas.operations import (
    AttendanceCreate,
    AttendanceSearch,
    AttendanceUpdate,
    FeeCreate,
    FeeSearch,
    FeeUpdate,
)
from app.services import operations
from app.services.auth import fees_allowed

router = APIRouter(
    prefix="/api/v1/staff",
    tags=["Attendance and monthly fees"],
    dependencies=[Depends(require_staff_gateway)],
)
DB = Annotated[Session, Depends(get_db)]
Staff = Annotated[tuple, Depends(current_staff)]
Writer = Annotated[tuple, Depends(csrf_staff)]


def fee_reader(staff: Staff):
    if not fees_allowed(staff[0]):
        raise HTTPException(
            403, "Fee access requires an admin or an explicitly authorised coach."
        )
    return staff


def fee_writer(staff: Writer):
    return fee_reader(staff)


FeeReader = Annotated[tuple, Depends(fee_reader)]
FeeWriter = Annotated[tuple, Depends(fee_writer)]


@router.post("/attendance", status_code=201)
def record_attendance(
    payload: AttendanceCreate, db: DB, staff: Writer, response: Response
):
    item, created = operations.create(db, "attendance", payload, staff[0])
    response.status_code = 201 if created else 200
    return operations.info(db, "attendance", item)


@router.post("/attendance/search")
def search_attendance(payload: AttendanceSearch, db: DB, staff: Writer):
    return operations.search(db, "attendance", payload)


@router.get("/attendance/{identity}")
def attendance_detail(identity: int, db: DB, staff: Staff):
    item = db.get(operations.Attendance, identity)
    if not item:
        raise HTTPException(404, "Record not found.")
    return operations.info(db, "attendance", item)


@router.patch("/attendance/{identity}")
def correct_attendance(identity: int, payload: AttendanceUpdate, db: DB, staff: Writer):
    return operations.info(
        db,
        "attendance",
        operations.correct(db, "attendance", identity, payload, staff[0]),
    )


@router.get("/attendance/{identity}/history")
def attendance_history(
    identity: int,
    db: DB,
    staff: Staff,
    before: Annotated[int | None, Query(ge=1)] = None,
):
    return operations.history(db, "attendance", identity, before)


@router.post("/fees", status_code=201)
def record_fee(payload: FeeCreate, db: DB, staff: FeeWriter, response: Response):
    item, created = operations.create(db, "fees", payload, staff[0])
    response.status_code = 201 if created else 200
    return operations.info(db, "fees", item)


@router.post("/fees/search")
def search_fees(payload: FeeSearch, db: DB, staff: FeeWriter):
    return operations.search(db, "fees", payload)


@router.get("/fees/{identity}")
def fee_detail(identity: int, db: DB, staff: FeeReader):
    item = db.get(operations.MonthlyFee, identity)
    if not item:
        raise HTTPException(404, "Record not found.")
    return operations.info(db, "fees", item)


@router.patch("/fees/{identity}")
def correct_fee(identity: int, payload: FeeUpdate, db: DB, staff: FeeWriter):
    return operations.info(
        db, "fees", operations.correct(db, "fees", identity, payload, staff[0])
    )


@router.get("/fees/{identity}/history")
def fee_history(
    identity: int,
    db: DB,
    staff: FeeReader,
    before: Annotated[int | None, Query(ge=1)] = None,
):
    return operations.history(db, "fees", identity, before)
