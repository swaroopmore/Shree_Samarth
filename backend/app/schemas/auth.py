from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def normalise_username(cls, value):
        return value.lower()


class RefreshInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(min_length=60, max_length=200)


class RevokeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID | None = None


class EnquiryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Literal["new", "contacted", "trial_scheduled", "trial_completed", "closed"]
    note: str = Field(min_length=3, max_length=1000)
    version: int = Field(ge=1)


class EnquirySearch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    q: str = Field(default="", max_length=100)
    status: (
        Literal["new", "contacted", "trial_scheduled", "trial_completed", "closed"]
        | None
    ) = None
    branch: Literal["Jogging Track, Savedi", "Wadia Park", "Not sure yet"] | None = None
    page: int = Field(default=1, ge=1, le=10000)
    limit: int = Field(default=20, ge=1, le=50)
