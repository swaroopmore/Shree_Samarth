from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

PlayingRole = Literal["batter", "bowler", "wicketkeeper", "all_rounder"]
BattingStyle = Literal["right_handed", "left_handed"]
BowlingStyle = Literal[
    "right_arm_fast",
    "left_arm_fast",
    "right_arm_medium",
    "left_arm_medium",
    "right_arm_off_spin",
    "right_arm_leg_spin",
    "left_arm_orthodox",
    "left_arm_wrist_spin",
    "does_not_bowl",
    "other",
]


def academy_today() -> date:
    return (datetime.now(UTC) + timedelta(hours=5, minutes=30)).date()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class BranchCreate(Input):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    is_active: bool = True


class BranchUpdate(Input):
    version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    is_active: bool


class SeasonCreate(Input):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    cutoff_date: date
    is_active: bool = True


class SeasonUpdate(Input):
    version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=100)
    cutoff_date: date
    is_active: bool


class Schedule(Input):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def ordered(self):
        if (
            self.start_time.tzinfo
            or self.end_time.tzinfo
            or self.start_time >= self.end_time
        ):
            raise ValueError(
                "Use an end time after the start time, in local academy time (IST)"
            )
        if (
            self.start_time.second
            or self.end_time.second
            or self.start_time.microsecond
            or self.end_time.microsecond
        ):
            raise ValueError("Use hours and minutes only")
        return self


class BatchFields(Input):
    name: str = Field(min_length=2, max_length=100)
    min_age: int | None = Field(default=None, ge=0, le=130)
    max_age: int | None = Field(default=None, ge=0, le=130)
    coach_ids: list[int] = Field(default_factory=list, max_length=20)
    schedule: list[Schedule] = Field(default_factory=list, max_length=14)
    is_active: bool = True

    @model_validator(mode="after")
    def valid(self):
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("Minimum age must not exceed maximum age")
        if any(value < 1 for value in self.coach_ids) or len(
            set(self.coach_ids)
        ) != len(self.coach_ids):
            raise ValueError("Coach IDs must be positive and unique")
        for index, first in enumerate(self.schedule):
            if any(
                first.weekday == second.weekday
                and first.start_time < second.end_time
                and second.start_time < first.end_time
                for second in self.schedule[index + 1 :]
            ):
                raise ValueError("A batch cannot have overlapping weekly sessions")
        return self


class BatchCreate(BatchFields):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9_-]+$")
    branch_id: int = Field(ge=1)
    season_id: int = Field(ge=1)


class BatchUpdate(BatchFields):
    version: int = Field(ge=1)


class PlayerFields(Input):
    full_name: str = Field(min_length=2, max_length=150)
    date_of_birth: date
    contact_name: str = Field(min_length=2, max_length=100)
    contact_email: EmailStr | None = Field(default=None, max_length=254)
    contact_phone: str | None = Field(default=None, max_length=20)
    branch_id: int = Field(ge=1)
    batch_id: int | None = Field(default=None, ge=1)
    declared_role: PlayingRole
    batting_style: BattingStyle | None = None
    bowling_style: BowlingStyle | None = None
    status: Literal["active", "inactive"] = "active"

    @field_validator("contact_phone")
    @classmethod
    def phone(cls, value):
        if not value:
            return None
        compact = (
            value.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
        )
        digits = compact.removeprefix("+")
        if not digits.isascii() or not digits.isdigit() or not 7 <= len(digits) <= 15:
            raise ValueError("Use 7–15 phone digits and an optional country code")
        return compact

    @model_validator(mode="after")
    def contact_and_dob(self):
        if not self.contact_email and not self.contact_phone:
            raise ValueError("Provide at least one contact email or phone")
        if not date(1900, 1, 1) <= self.date_of_birth <= academy_today():
            raise ValueError(
                "Date of birth must be a real past date on or after 1900-01-01"
            )
        return self


class PlayerCreate(PlayerFields):
    registration_key: UUID
    registration_date: date
    registration_authorized: Literal[True]

    @field_validator("registration_authorized", mode="before")
    @classmethod
    def explicit_authorisation(cls, value):
        if value is not True:
            raise ValueError(
                "Confirm that the academy has authorised this registration"
            )
        return value

    @model_validator(mode="after")
    def registration_dates(self):
        if not self.date_of_birth <= self.registration_date <= academy_today():
            raise ValueError(
                "Registration date must be between the date of birth and today"
            )
        return self


class PlayerUpdate(PlayerFields):
    version: int = Field(ge=1)


class RoleConfirmation(Input):
    version: int = Field(ge=1)
    coach_confirmed_role: PlayingRole


class PlayerSearch(Input):
    q: str = Field(default="", max_length=100)
    branch_id: int | None = Field(default=None, ge=1)
    batch_id: int | None = Field(default=None, ge=1)
    status: Literal["active", "inactive"] | None = None
    playing_role: PlayingRole | None = None
    page: int = Field(default=1, ge=1, le=10000)
    limit: int = Field(default=20, ge=1, le=50)
