from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root directory: C:\Projects\SSCA
BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Application settings
    APP_NAME: str = "Shri Samarth Cricket Academy"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Database settings
    DB_HOST: str
    DB_PORT: int = 3306
    DB_NAME: str
    DB_USER: str
    DB_PASSWORD: str
    ADMISSIONS_GATEWAY_KEY: SecretStr = SecretStr("")
    STAFF_GATEWAY_KEY: SecretStr = SecretStr("")
    JWT_SECRET_KEY: SecretStr = SecretStr("")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PLAYER_ID_PREFIX: str = Field(default="SSCA", pattern=r"^[A-Z][A-Z0-9]{1,11}$")
    PLAYER_ID_MIN_DIGITS: int = Field(default=3, ge=1, le=8)

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Create one settings object for the application
settings = Settings()


# What does this file do?
# - Reads values from the root .env file.
# - Validates the configuration.
# - Makes the settings available throughout the backend.
# - Avoids hardcoding database credentials in Python.
