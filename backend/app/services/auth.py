import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    access_token,
    digest,
    password_hasher,
    same_digest,
    verify_password,
)
from app.models import AuthEvent, AuthRateBucket, StaffSession, UsedRefreshToken, User
from app.models.academy import Player
from app.models.admissions import utc_now


def staff_allowed(user: User) -> bool:
    return user.is_active and bool(
        {role.name for role in user.roles} & {"admin", "coach"}
    )


def player_for(db, user):
    if (
        not user
        or not user.is_active
        or {role.name for role in user.roles} != {"player"}
    ):
        return None
    return db.scalar(
        select(Player).where(Player.user_id == user.id, Player.status == "active")
    )


def portal_allowed(db, user, realm):
    return staff_allowed(user) if realm == "staff" else player_for(db, user) is not None


def enquiries_allowed(user: User) -> bool:
    roles = {role.name for role in user.roles}
    return user.is_active and (
        "admin" in roles or ("coach" in roles and user.can_manage_enquiries)
    )


def fees_allowed(user: User) -> bool:
    roles = {role.name for role in user.roles}
    return user.is_active and (
        "admin" in roles or ("coach" in roles and user.can_manage_fees)
    )


def user_info(user: User):
    return {
        "id": user.id,
        "username": user.username,
        "roles": sorted(role.name for role in user.roles),
        "can_manage_enquiries": enquiries_allowed(user),
        "can_manage_academy": "admin" in {role.name for role in user.roles},
        "can_manage_fees": fees_allowed(user),
    }


def audit(db, user_id, session_id, action):
    db.add(AuthEvent(user_id=user_id, session_id=session_id, action=action))


def throttle_login(db: Session, username: str):
    now = int(time.time())
    window = now // 900
    for label, limit in [("all-login", 100), (f"login:{username}", 5)]:
        key = hmac.new(
            settings.STAFF_GATEWAY_KEY.get_secret_value().encode(),
            label.encode(),
            hashlib.sha256,
        ).hexdigest()
        values = {
            "key": key,
            "window": window,
            "count": 0,
            "expires_at": datetime.fromtimestamp((window + 1) * 900, UTC).replace(
                tzinfo=None
            ),
        }
        if db.get_bind().dialect.name == "mysql":
            db.execute(
                mysql_insert(AuthRateBucket)
                .values(**values)
                .on_duplicate_key_update(count=AuthRateBucket.count)
            )
        else:
            db.execute(
                sqlite_insert(AuthRateBucket).values(**values).on_conflict_do_nothing()
            )
        result = db.execute(
            update(AuthRateBucket)
            .where(
                AuthRateBucket.key == key,
                AuthRateBucket.window == window,
                AuthRateBucket.count < limit,
            )
            .values(count=AuthRateBucket.count + 1)
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(
                429,
                "Too many sign-in attempts. Try again later.",
                headers={"Retry-After": str(900 - now % 900)},
            )
    db.commit()  # Failed password attempts must consume a slot too.


def token_bundle(user: User, session: StaffSession, refresh: str, csrf: str):
    remaining = max(0, int((session.expires_at - utc_now()).total_seconds()))
    return {
        "access_token": access_token(user.id, session.id, session.realm),
        "refresh_token": refresh,
        "csrf_token": csrf,
        "access_max_age": settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "refresh_max_age": remaining,
        "user": user_info(user)
        if session.realm == "staff"
        else {"username": user.username},
    }


def login(db: Session, username: str, password: str, realm: str = "staff"):
    throttle_login(db, username if realm == "staff" else f"player:{username}")
    user = db.scalar(select(User).where(User.username == username).with_for_update())
    valid = verify_password(user.password_hash if user else None, password)
    if not valid or not user or not user.is_active:
        audit(db, user.id if user else None, None, "login_failed")
        db.commit()
        raise HTTPException(401, "Invalid username or password.")
    if not portal_allowed(db, user, realm):
        audit(db, user.id, None, "login_access_denied")
        db.commit()
        raise HTTPException(403, "This account does not have access to this portal.")
    if password_hasher.check_needs_rehash(user.password_hash):
        user.password_hash = password_hasher.hash(password)
    session_id = str(uuid4())
    refresh = f"{session_id}.{secrets.token_urlsafe(48)}"
    csrf = secrets.token_urlsafe(32)
    session = StaffSession(
        id=session_id,
        user_id=user.id,
        realm=realm,
        refresh_hash=digest(refresh),
        csrf_hash=digest(csrf),
        expires_at=utc_now() + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    audit(db, user.id, session.id, "login")
    db.commit()
    return token_bundle(user, session, refresh, csrf)


def refresh_session(
    db: Session, token: str, csrf: str, logout: bool = False, realm: str = "staff"
):
    try:
        session_id = str(UUID(token.split(".", 1)[0]))
    except (ValueError, AttributeError):
        raise HTTPException(401, "Please sign in again.") from None
    session = db.scalar(
        select(StaffSession).where(StaffSession.id == session_id).with_for_update()
    )
    if (
        not session
        or session.realm != realm
        or session.revoked_at
        or session.expires_at <= utc_now()
    ):
        raise HTTPException(401, "Please sign in again.")
    user = db.get(User, session.user_id)
    if not user or not portal_allowed(db, user, realm):
        session.revoked_at = utc_now()
        audit(db, session.user_id, session.id, "access_disabled")
        db.commit()
        raise HTTPException(401, "Please sign in again.")
    if not same_digest(csrf, session.csrf_hash):
        raise HTTPException(403, "The session security check failed. Reload and retry.")
    if not same_digest(token, session.refresh_hash):
        consumed = db.get(UsedRefreshToken, digest(token))
        if consumed and consumed.session_id == session.id:
            session.revoked_at = utc_now()
            audit(db, user.id, session.id, "refresh_reuse_revoked")
            db.commit()
        raise HTTPException(401, "Please sign in again.")
    if logout:
        session.revoked_at = utc_now()
        audit(db, user.id, session.id, "logout")
        db.commit()
        return {"message": "Signed out."}
    db.add(UsedRefreshToken(token_hash=session.refresh_hash, session_id=session.id))
    refresh = f"{session.id}.{secrets.token_urlsafe(48)}"
    session.refresh_hash = digest(refresh)
    audit(db, user.id, session.id, "refresh")
    db.commit()
    return token_bundle(user, session, refresh, csrf)
