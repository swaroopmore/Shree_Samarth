from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import password_hasher
from app.main import app
from app.models import (
    AdmissionEnquiry,
    AuthEvent,
    EnquiryEvent,
    Role,
    StaffSession,
    UsedRefreshToken,
    User,
)
from app.models.admissions import utc_now
from app.staff_accounts import create_staff, revoke_user_sessions, set_password

KEY = "staff-test-gateway-key-with-32-or-more-characters"
PASSWORD = "only-a-synthetic-test-passphrase-123"


@pytest.fixture
def auth(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "STAFF_GATEWAY_KEY", SecretStr(KEY))
    monkeypatch.setattr(
        settings, "JWT_SECRET_KEY", SecretStr("test-signing-secret-" * 5)
    )
    with Session(engine) as db:
        create_staff(db, "testadmin", PASSWORD, "admin")
        create_staff(db, "allowedcoach", PASSWORD, "coach", enquiries=True)
        create_staff(db, "othercoach", PASSWORD, "coach")
        player = User(
            username="testplayer",
            password_hash=password_hasher.hash(PASSWORD),
            roles=[Role(name="player")],
            can_manage_enquiries=True,
        )
        db.add(player)
        db.add(
            AdmissionEnquiry(
                reference=str(uuid4()),
                submission_key=str(uuid4()),
                payload_hash="a" * 64,
                contact_name="Test enquiry",
                email="test@example.com",
                phone=None,
                preferred_branch="Wadia Park",
                message="Synthetic test",
            )
        )
        db.commit()

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as client:
        yield client, engine
    app.dependency_overrides.clear()
    engine.dispose()


def login(client, username="testadmin", password=PASSWORD):
    return client.post(
        "/api/v1/staff/auth/login",
        json={"username": username, "password": password},
        headers={"X-Staff-Key": KEY},
    )


def headers(tokens, csrf=True):
    return {
        "X-Staff-Key": KEY,
        "Authorization": f"Bearer {tokens['access_token']}",
        **({"X-CSRF-Token": tokens["csrf_token"]} if csrf else {}),
    }


def renew(client, tokens, path="refresh", csrf=None):
    return client.post(
        f"/api/v1/staff/auth/{path}",
        json={"refresh_token": tokens["refresh_token"]},
        headers={
            "X-Staff-Key": KEY,
            "X-CSRF-Token": csrf if csrf is not None else tokens["csrf_token"],
        },
    )


def test_login_hashes_and_authorisation(auth):
    client, engine = auth
    response = login(client, "TESTADMIN")
    assert response.status_code == 200
    tokens = response.json()
    assert tokens["access_max_age"] == 900
    assert tokens["refresh_max_age"] <= 7 * 86400
    me = client.get("/api/v1/staff/auth/me", headers=headers(tokens))
    assert me.status_code == 200 and me.headers["cache-control"] == "no-store"
    assert me.json()["username"] == "testadmin"
    assert "password_hash" not in me.text
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.username == "testadmin"))
        assert user.password_hash.startswith("$argon2id$")
        session = db.scalar(select(StaffSession))
        assert session.refresh_hash != tokens["refresh_token"]
        assert session.csrf_hash != tokens["csrf_token"]
    assert (
        client.get("/api/v1/staff/enquiries", headers=headers(tokens)).status_code
        == 200
    )


def test_invalid_credentials_are_generic_and_counted(auth):
    client, _ = auth
    first = login(client, password="wrong")
    second = login(client, "missinguser", "wrong")
    assert first.status_code == second.status_code == 401
    assert first.json() == second.json()
    for _ in range(4):
        assert login(client, password="wrong").status_code == 401
    limited = login(client)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_staff_permissions(auth):
    client, _ = auth
    other = login(client, "othercoach")
    assert other.status_code == 200
    assert other.json()["user"]["can_manage_enquiries"] is False
    assert (
        client.get("/api/v1/staff/enquiries", headers=headers(other.json())).status_code
        == 403
    )
    assert login(client, "testplayer").status_code == 403
    tokens = login(client, "allowedcoach").json()
    assert (
        client.get("/api/v1/staff/enquiries", headers=headers(tokens)).status_code
        == 200
    )
    assert client.get("/api/v1/staff/enquiries").status_code == 403
    assert (
        client.get("/api/v1/staff/enquiries", headers={"X-Staff-Key": KEY}).status_code
        == 401
    )


def test_permission_and_activation_changes_take_effect_immediately(auth):
    client, engine = auth
    tokens = login(client, "allowedcoach").json()
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.username == "allowedcoach"))
        user.can_manage_enquiries = False
        db.commit()
    assert (
        client.get("/api/v1/staff/enquiries", headers=headers(tokens)).status_code
        == 403
    )
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.username == "allowedcoach"))
        user.is_active = False
        db.commit()
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 401
    )
    assert login(client, "allowedcoach").status_code == 401


def test_refresh_rotation_and_reuse_revocation(auth):
    client, engine = auth
    first = login(client).json()
    assert renew(client, first, csrf="wrong").status_code == 403
    second = renew(client, first)
    assert second.status_code == 200
    assert second.json()["refresh_token"] != first["refresh_token"]
    assert renew(client, first).status_code == 401
    assert renew(client, second.json()).status_code == 401
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(first)).status_code == 401
    )
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(UsedRefreshToken)) == 1
        assert db.scalar(
            select(AuthEvent).where(AuthEvent.action == "refresh_reuse_revoked")
        )


def test_unknown_refresh_value_does_not_revoke_a_real_session(auth):
    client, _ = auth
    tokens = login(client).json()
    wrong = {
        **tokens,
        "refresh_token": tokens["refresh_token"].split(".")[0] + "." + "x" * 64,
    }
    assert renew(client, wrong).status_code == 401
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 200
    )


def test_logout_and_csrf(auth):
    client, _ = auth
    tokens = login(client).json()
    assert renew(client, tokens, path="logout", csrf="").status_code == 403
    assert renew(client, tokens, path="logout").status_code == 200
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 401
    )


def test_absolute_session_expiry(auth):
    client, engine = auth
    tokens = login(client).json()
    with Session(engine) as db:
        session = db.scalar(select(StaffSession))
        session.expires_at = utc_now() - timedelta(seconds=1)
        db.commit()
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 401
    )
    assert renew(client, tokens).status_code == 401


@pytest.mark.parametrize(
    "change", [{"exp": 1}, {"aud": "other"}, {"iss": "other"}, {"type": "refresh"}]
)
def test_invalid_jwt_claims_are_rejected(auth, change):
    client, _ = auth
    tokens = login(client).json()
    claims = jwt.decode(tokens["access_token"], options={"verify_signature": False})
    tokens["access_token"] = jwt.encode(
        {**claims, **change},
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 401
    )


def test_session_listing_and_revocation_are_owner_scoped(auth):
    client, _ = auth
    first, second, other = (
        login(client).json(),
        login(client).json(),
        login(client, "allowedcoach").json(),
    )
    rows = client.get("/api/v1/staff/auth/sessions", headers=headers(first)).json()
    assert len(rows) == 2
    other_id = jwt.decode(other["access_token"], options={"verify_signature": False})[
        "sid"
    ]
    assert (
        client.post(
            "/api/v1/staff/auth/sessions/revoke",
            json={"session_id": other_id},
            headers=headers(first),
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/staff/auth/sessions/revoke", json={}, headers=headers(first, False)
        ).status_code
        == 403
    )
    response = client.post(
        "/api/v1/staff/auth/sessions/revoke", json={}, headers=headers(first)
    )
    assert response.status_code == 200 and response.json()["signed_out"]
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(second)).status_code == 401
    )
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(other)).status_code == 200
    )


def test_password_reset_revokes_sessions(auth):
    client, engine = auth
    tokens = login(client).json()
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.username == "testadmin"))
        set_password(user, "a-new-synthetic-long-passphrase")
        revoke_user_sessions(db, user, "test_password_reset")
        db.commit()
    assert (
        client.get("/api/v1/staff/auth/me", headers=headers(tokens)).status_code == 401
    )
    assert login(client).status_code == 401
    assert login(client, password="a-new-synthetic-long-passphrase").status_code == 200


def test_enquiry_updates_are_verified_and_versioned(auth):
    client, engine = auth
    tokens = login(client).json()
    result = client.get("/api/v1/staff/enquiries", headers=headers(tokens)).json()
    assert result["total"] == 1
    item = result["items"][0]
    url = f"/api/v1/staff/enquiries/{item['reference']}"
    change = {
        "status": "contacted",
        "note": "Synthetic verified follow-up",
        "version": item["version"],
    }
    assert (
        client.patch(url, json=change, headers=headers(tokens, False)).status_code
        == 403
    )
    assert (
        client.patch(
            url, json={**change, "actor": "someone else"}, headers=headers(tokens)
        ).status_code
        == 422
    )
    saved = client.patch(url, json=change, headers=headers(tokens))
    assert saved.status_code == 200
    assert saved.json()["version"] == item["version"] + 1
    assert saved.json()["history"][-1]["actor_user_id"] == tokens["user"]["id"]
    assert saved.json()["history"][-1]["actor"] == "testadmin"
    assert client.patch(url, json=change, headers=headers(tokens)).status_code == 409
    assert (
        client.get(url, headers=headers(tokens)).json()["email"] == "test@example.com"
    )
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(EnquiryEvent)) == 1


def test_search_filters_pagination_and_limits(auth):
    client, _ = auth
    tokens = login(client).json()
    assert (
        client.get(
            "/api/v1/staff/enquiries?status=closed", headers=headers(tokens)
        ).json()["total"]
        == 0
    )
    assert (
        client.get(
            "/api/v1/staff/enquiries?branch=Wadia%20Park&q=Test",
            headers=headers(tokens),
        ).json()["total"]
        == 1
    )
    assert (
        client.get("/api/v1/staff/enquiries?q=%25", headers=headers(tokens)).json()[
            "total"
        ]
        == 0
    )
    assert (
        client.get(
            "/api/v1/staff/enquiries?page=2&limit=1", headers=headers(tokens)
        ).json()["items"]
        == []
    )
    assert (
        client.get(
            "/api/v1/staff/enquiries?limit=51", headers=headers(tokens)
        ).status_code
        == 422
    )
    assert (
        client.get(
            f"/api/v1/staff/enquiries/{uuid4()}", headers=headers(tokens)
        ).status_code
        == 404
    )


def test_gateway_config_and_body_bounds(auth, monkeypatch):
    client, _ = auth
    assert (
        client.post("/api/v1/staff/auth/login", content="x" * 8193).status_code == 413
    )
    assert (
        client.post(
            "/api/v1/staff/auth/login",
            json={"username": "testadmin", "password": PASSWORD},
        ).status_code
        == 403
    )
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", SecretStr("CHANGE_LOCALLY"))
    assert login(client).status_code == 503
