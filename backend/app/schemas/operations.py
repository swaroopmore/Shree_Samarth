from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.academy import Input, PlayingRole, academy_today

AttendanceStatus = Literal["present", "absent", "excused"]
FeeStatus = Literal["paid", "pending"]


class Change(Input):
    request_key: UUID
    reason: str = Field(default="", max_length=500)


class AttendanceCreate(Change):
    player_id: int = Field(ge=1)
    attendance_date: date
    branch_id: int = Field(ge=1)
    batch_id: int = Field(ge=1)
    status: AttendanceStatus

    @model_validator(mode="after")
    def past_day(self):
        if not date(1900, 1, 1) <= self.attendance_date <= academy_today():
            raise ValueError(
                "Attendance date must be on or after 1900-01-01 and no later than today"
            )
        return self


class AttendanceUpdate(Change):
    version: int = Field(ge=1)
    status: AttendanceStatus
    reason: str = Field(min_length=3, max_length=500)


class FeeCreate(Change):
    player_id: int = Field(ge=1)
    year: int = Field(ge=1900, le=9999)
    month: int = Field(ge=1, le=12)
    status: FeeStatus

    @model_validator(mode="after")
    def period(self):
        today = academy_today()
        if (self.year, self.month) > (today.year, today.month):
            raise ValueError("Choose the current month or an earlier month")
        return self


class FeeUpdate(Change):
    version: int = Field(ge=1)
    status: FeeStatus
    reason: str = Field(min_length=3, max_length=500)


class Search(Input):
    q: str = Field(default="", max_length=100)
    branch_id: int | None = Field(default=None, ge=1)
    batch_id: int | None = Field(default=None, ge=1)
    page: int = Field(default=1, ge=1, le=10000)
    limit: int = Field(default=20, ge=1, le=50)


class AttendanceSearch(Search):
    date_from: date
    date_to: date
    status: AttendanceStatus | None = None

    @model_validator(mode="after")
    def dates(self):
        if self.date_to < self.date_from or (self.date_to - self.date_from).days > 366:
            raise ValueError(
                "Choose an ordered attendance date range of at most 367 days"
            )
        return self


class FeeSearch(Search):
    year: int = Field(ge=1900, le=9999)
    month: int = Field(ge=1, le=12)
    status: FeeStatus | None = None
    playing_role: PlayingRole | None = None
    coach_id: int | None = Field(default=None, ge=1)
    min_age: int | None = Field(default=None, ge=0, le=130)
    max_age: int | None = Field(default=None, ge=0, le=130)

    @model_validator(mode="after")
    def ages(self):
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("Minimum age must not exceed maximum age")
        return self
