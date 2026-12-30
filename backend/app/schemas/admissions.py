from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Branch = Literal["Jogging Track, Savedi", "Wadia Park", "Not sure yet"]


class EnquiryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    submission_key: UUID
    contact_name: str = Field(min_length=2, max_length=100)
    email: EmailStr = Field(max_length=254)
    phone: str | None = Field(default=None, max_length=20)
    preferred_branch: Branch
    message: str = Field(default="", max_length=1000)
    adult_contact_consent: Literal[True]
    website: str = Field(default="", max_length=0, description="Leave this field empty")

    @field_validator("adult_contact_consent", mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError("Please explicitly confirm adult contact consent")
        return value

    @field_validator("contact_name", "message")
    @classmethod
    def readable_text(cls, value: str) -> str:
        if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
            raise ValueError("Remove unsupported control characters")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if not value:
            return None
        compact = (
            value.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
        )
        digits = compact.removeprefix("+")
        if not digits.isascii() or not digits.isdigit() or not 7 <= len(digits) <= 15:
            raise ValueError(
                "Enter a phone number with 7–15 digits and an optional country code"
            )
        return compact


class EnquiryReceipt(BaseModel):
    reference: str
    status: Literal["received"] = "received"
    message: str = "Your enquiry has been saved. Keep this reference for follow-up. This is not a registration or trial confirmation."
