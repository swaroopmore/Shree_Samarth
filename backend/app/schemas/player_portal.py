from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class InviteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)


class AccountAction(InviteInput):
    action: Literal["deactivate", "revoke_sessions"]


class ActivationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=80, max_length=160)
    password: SecretStr = Field(min_length=15, max_length=128)


class PasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=15, max_length=128)
