import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

from app.core.config import settings

password_hasher = PasswordHasher()
_dummy_hash = password_hasher.hash("dummy-password-for-constant-work-verification")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def verify_password(encoded: str | None, supplied: str) -> bool:
    try:
        valid = password_hasher.verify(encoded or _dummy_hash, supplied)
        return bool(encoded) and valid
    except (VerificationError, InvalidHashError):
        return False


def require_auth_config():
    key = settings.JWT_SECRET_KEY.get_secret_value()
    gateway = settings.STAFF_GATEWAY_KEY.get_secret_value()
    if (
        len(key) < 48
        or key.startswith(("CHANGE", "GENERATE"))
        or len(gateway) < 32
        or gateway.startswith("GENERATE")
    ):
        raise HTTPException(503, "Staff sign-in is temporarily unavailable.")
    if (
        not 1 <= settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 30
        or not 1 <= settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS <= 30
    ):
        raise HTTPException(503, "Staff session configuration is unavailable.")


def access_token(user_id: int, session_id: str, realm: str = "staff") -> str:
    require_auth_config()
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": session_id,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES),
            "iss": "ssca-api",
            "aud": f"ssca-{realm}",
        },
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm="HS256",
    )


def decode_access(token: str, realm: str = "staff"):
    require_auth_config()
    try:
        claims = jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=["HS256"],
            issuer="ssca-api",
            audience=f"ssca-{realm}",
            options={"require": ["sub", "sid", "type", "iat", "exp", "iss", "aud"]},
        )
        if claims["type"] != "access":
            raise ValueError("Wrong token type")
        UUID(claims["sid"])
        if not claims["sub"].isdigit() or int(claims["sub"]) < 1:
            raise ValueError("Invalid subject")
        return claims
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Please sign in again.") from None


def same_digest(raw: str, stored: str) -> bool:
    return secrets.compare_digest(digest(raw), stored)
