from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, insert, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import access_token, digest, password_hasher
from app.main import app
from app.models import Role, StaffSession, User
from app.models.academy import (
    AcademyEvent,
    Batch,
    Branch,
    Player,
    PlayerNumber,
    Season,
    batch_coaches,
)
from app.models.admissions import utc_now
from app.services.academy import age_at

KEY = "academy-test-gateway-key-long-enough-for-validation"
PASSWORD = "synthetic-academy-test-passphrase"
PASSWORD_HASH = password_hasher.hash(PASSWORD)
ROOT = "/api/v1/staff/academy"


@pytest.fixture
def academy(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "STAFF_GATEWAY_KEY", SecretStr(KEY))
    monkeypatch.setattr(
        settings, "JWT_SECRET_KEY", SecretStr("academy-test-signing-key-" * 4)
    )
    with Session(engine) as db:
        for name in ("admin", "coach", "player"):
            db.add(
                User(
                    username=name, password_hash=PASSWORD_HASH, roles=[Role(name=name)]
                )
            )
        db.add_all(
            [
                Branch(code="ONE", name="Test branch one"),
                Branch(code="TWO", name="Test branch two"),
            ]
        )
        db.add(
            Season(
                code="TEST", name="Synthetic test season", cutoff_date=date(2025, 1, 1)
            )
        )
        db.flush()
        db.add(
            Batch(
                code="TEST",
                name="Synthetic test batch",
                branch_id=1,
                season_id=1,
                min_age=10,
                max_age=16,
            )
        )
        db.commit()
        db.execute(insert(batch_coaches).values(batch_id=1, coach_id=2))
        db.commit()

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as client:
        tokens = {}
        for name in ("admin", "coach"):
            response = client.post(
                "/api/v1/staff/auth/login",
                json={"username": name, "password": PASSWORD},
                headers={"X-Staff-Key": KEY},
            )
            assert response.status_code == 200
            tokens[name] = response.json()
        sid = str(uuid4())
        with Session(engine) as db:
            db.add(
                StaffSession(
                    id=sid,
                    user_id=3,
                    refresh_hash=digest("test-refresh"),
                    csrf_hash=digest("test-csrf"),
                    expires_at=utc_now() + timedelta(days=1),
                )
            )
            db.commit()
        tokens["player"] = {
            "access_token": access_token(3, sid),
            "csrf_token": "test-csrf",
        }
        yield client, engine, tokens
    app.dependency_overrides.clear()
    engine.dispose()


def headers(context, role="admin", csrf=True):
    tokens = context[2][role]
    return {
        "X-Staff-Key": KEY,
        "Authorization": f"Bearer {tokens['access_token']}",
        **({"X-CSRF-Token": tokens["csrf_token"]} if csrf else {}),
    }


def data(**changes):
    return {
        "registration_key": str(uuid4()),
        "full_name": "Synthetic player",
        "date_of_birth": "2012-06-01",
        "contact_name": "Synthetic guardian",
        "contact_email": "guardian@example.com",
        "contact_phone": None,
        "branch_id": 1,
        "batch_id": 1,
        "declared_role": "batter",
        "batting_style": "right_handed",
        "bowling_style": None,
        "registration_date": "2025-01-10",
        "status": "active",
        "registration_authorized": True,
        **changes,
    }


def register(context, payload=None):
    return context[0].post(
        ROOT + "/players", json=payload or data(), headers=headers(context)
    )


def test_registration_unique_ids_retry_and_no_account(academy):
    client, engine, _ = academy
    payload = data()
    first = register(academy, payload)
    assert first.status_code == 201
    item = first.json()
    assert item["player_code"] == "SSCA-2025-001"
    assert item["age_at_cutoff"] == 12
    assert item["cutoff_date"] == "2025-01-01"
    assert item["login_account_linked"] is False
    retry = register(academy, payload)
    assert retry.status_code == 200 and retry.json()["id"] == item["id"]
    assert register(academy, data()).json()["player_code"] == "SSCA-2025-002"
    assert register(academy, {**payload, "full_name": "Changed"}).status_code == 409
    with Session(engine) as db:
        assert db.get(Player, item["id"]).date_of_birth == date(2012, 6, 1)
        assert db.scalar(select(func.count()).select_from(User)) == 3
        assert db.get(PlayerNumber, 2025).last_value == 2
        assert db.scalar(select(func.count()).select_from(AcademyEvent)) == 2
    assert (
        client.get(
            ROOT + f"/players/{item['id']}", headers=headers(academy, "coach")
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"registration_authorized": False},
        {"registration_authorized": 1},
        {"contact_email": None},
        {"contact_phone": "not a phone"},
        {"date_of_birth": "2999-01-01"},
        {"registration_date": "2010-01-01"},
        {"player_code": "OVERRIDE"},
        {"declared_role": "invented"},
        {"contact_email": "invalid"},
    ],
)
def test_validation_does_not_persist(academy, changes):
    assert register(academy, data(**changes)).status_code == 422
    with Session(academy[1]) as db:
        assert db.scalar(select(func.count()).select_from(Player)) == 0


def test_branch_batch_and_age_constraints_rollback_number(academy):
    assert register(academy, data(branch_id=2)).status_code == 422
    assert register(academy, data(date_of_birth="2018-06-01")).status_code == 422
    assert register(academy, data(batch_id=999)).status_code == 404
    with Session(academy[1]) as db:
        assert db.get(PlayerNumber, 2025) is None
    assert register(academy).json()["player_code"] == "SSCA-2025-001"


def test_permissions_and_csrf(academy):
    client, _, _ = academy
    assert (
        client.get(ROOT + "/overview", headers=headers(academy, "coach")).status_code
        == 200
    )
    assert (
        client.get(ROOT + "/overview", headers=headers(academy, "player")).status_code
        == 403
    )
    assert (
        client.get(ROOT + "/overview", headers={"X-Staff-Key": KEY}).status_code == 401
    )
    assert (
        client.post(
            ROOT + "/players", json=data(), headers=headers(academy, "coach")
        ).status_code
        == 403
    )
    assert (
        client.post(
            ROOT + "/players", json=data(), headers=headers(academy, csrf=False)
        ).status_code
        == 403
    )
    item = register(academy).json()
    assert (
        client.get(
            ROOT + f"/players/{item['id']}", headers=headers(academy, "player")
        ).status_code
        == 403
    )
    assert (
        client.post(
            ROOT + "/players/search", json={}, headers=headers(academy, "coach")
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/staff/enquiries", headers=headers(academy, "coach")
        ).status_code
        == 403
    )


def test_coaches_can_read_all_branches_and_confirm_roles(academy):
    client, engine, _ = academy
    first = register(academy).json()
    second = register(academy, data(branch_id=2, batch_id=None)).json()
    result = client.post(
        ROOT + "/players/search", json={}, headers=headers(academy, "coach")
    )
    assert result.json()["total"] == 2
    assert (
        client.get(
            ROOT + f"/players/{second['id']}", headers=headers(academy, "coach")
        ).json()["contact_email"]
        == "guardian@example.com"
    )
    url = ROOT + f"/players/{first['id']}/role"
    change = {"version": first["version"], "coach_confirmed_role": "all_rounder"}
    confirmed = client.post(url, json=change, headers=headers(academy, "coach"))
    assert confirmed.status_code == 200
    assert confirmed.json()["declared_role"] == "batter"
    assert confirmed.json()["coach_confirmed_role"] == "all_rounder"
    assert (
        client.post(url, json=change, headers=headers(academy, "coach")).status_code
        == 409
    )
    assert (
        client.post(
            url,
            json={**change, "version": 2, "declared_role": "bowler"},
            headers=headers(academy, "coach"),
        ).status_code
        == 422
    )
    history = client.get(
        ROOT + f"/players/{first['id']}/history", headers=headers(academy, "coach")
    ).json()["items"]
    assert history[0]["actor_user_id"] == 2
    assert history[0]["details"]["coach_confirmed_role"] == {
        "before": None,
        "after": "all_rounder",
    }
    with Session(engine) as db:
        db.get(User, 2).is_active = False
        db.commit()
    assert (
        client.get(ROOT + "/overview", headers=headers(academy, "coach")).status_code
        == 401
    )


def batch_payload(**changes):
    return {
        "code": "NEW_BATCH",
        "name": "Synthetic new batch",
        "branch_id": 1,
        "season_id": 1,
        "min_age": 10,
        "max_age": 16,
        "coach_ids": [2],
        "schedule": [{"weekday": 0, "start_time": "17:00", "end_time": "18:00"}],
        **changes,
    }


def test_batch_creation_schedule_and_updates(academy):
    client, _, _ = academy
    first = client.post(
        ROOT + "/batches", json=batch_payload(), headers=headers(academy)
    )
    assert first.status_code == 201
    item = first.json()
    assert item["coach_ids"] == [2] and item["schedule"][0]["start_time"] == "17:00"
    assert (
        client.post(
            ROOT + "/batches", json=batch_payload(), headers=headers(academy)
        ).status_code
        == 409
    )
    change = {
        key: value
        for key, value in batch_payload().items()
        if key not in ("code", "branch_id", "season_id")
    }
    change.update(version=item["version"], name="Updated", coach_ids=[], schedule=[])
    update = client.patch(
        ROOT + f"/batches/{item['id']}", json=change, headers=headers(academy)
    )
    assert update.status_code == 200 and update.json()["schedule"] == []
    assert (
        client.patch(
            ROOT + f"/batches/{item['id']}", json=change, headers=headers(academy)
        ).status_code
        == 409
    )
    assert (
        client.patch(
            ROOT + f"/batches/{item['id']}",
            json={**change, "version": 2, "branch_id": 2},
            headers=headers(academy),
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"coach_ids": [1]},
        {"coach_ids": [999]},
        {"coach_ids": [2, 2]},
        {"min_age": 20, "max_age": 10},
        {"schedule": [{"weekday": 7, "start_time": "17:00", "end_time": "18:00"}]},
        {"schedule": [{"weekday": 0, "start_time": "18:00", "end_time": "17:00"}]},
        {
            "schedule": [
                {"weekday": 0, "start_time": "17:00", "end_time": "18:00"},
                {"weekday": 0, "start_time": "17:30", "end_time": "19:00"},
            ]
        },
    ],
)
def test_invalid_batch_data(academy, changes):
    assert (
        academy[0]
        .post(
            ROOT + "/batches", json=batch_payload(**changes), headers=headers(academy)
        )
        .status_code
        == 422
    )


def test_season_cutoff_is_explicit_and_locked_after_use(academy):
    client, _, _ = academy
    created = client.post(
        ROOT + "/seasons",
        json={"code": "NEXT", "name": "Configured season", "cutoff_date": "2025-04-01"},
        headers=headers(academy),
    )
    assert created.status_code == 201
    assert (
        client.post(
            ROOT + "/seasons",
            json={"code": "MISSING", "name": "Missing cutoff"},
            headers=headers(academy),
        ).status_code
        == 422
    )
    register(academy)
    change = {
        "version": 1,
        "name": "Changed",
        "cutoff_date": "2025-05-01",
        "is_active": True,
    }
    assert (
        client.patch(
            ROOT + "/seasons/1", json=change, headers=headers(academy)
        ).status_code
        == 409
    )
    overview = client.get(ROOT + "/overview", headers=headers(academy)).json()
    assert (
        next(item for item in overview["seasons"] if item["id"] == 1)["cutoff_date"]
        == "2025-01-01"
    )


def test_existing_players_prevent_invalid_batch_age_edits(academy):
    register(academy)
    change = {
        "version": 1,
        "name": "Invalid new range",
        "min_age": 16,
        "max_age": 18,
        "coach_ids": [2],
        "schedule": [],
        "is_active": True,
    }
    assert (
        academy[0]
        .patch(ROOT + "/batches/1", json=change, headers=headers(academy))
        .status_code
        == 409
    )
    with Session(academy[1]) as db:
        assert db.get(Batch, 1).max_age == 16


def test_deactivation_preserves_history_and_blocks_new_assignments(academy):
    client, engine, _ = academy
    item = register(academy).json()
    assert (
        client.patch(
            ROOT + "/branches/1",
            json={
                "version": 1,
                "name": "Test branch one",
                "address": None,
                "is_active": False,
            },
            headers=headers(academy),
        ).status_code
        == 200
    )
    assert register(academy).status_code == 422
    change = {
        key: value
        for key, value in data().items()
        if key
        not in ("registration_key", "registration_authorized", "registration_date")
    }
    change.update(version=item["version"], status="inactive")
    saved = client.patch(
        ROOT + f"/players/{item['id']}", json=change, headers=headers(academy)
    )
    assert (
        saved.status_code == 200 and saved.json()["player_code"] == item["player_code"]
    )
    assert (
        client.patch(
            ROOT + f"/players/{item['id']}",
            json={**change, "version": 2, "status": "active"},
            headers=headers(academy),
        ).status_code
        == 422
    )
    assert (
        client.delete(
            ROOT + f"/players/{item['id']}", headers=headers(academy)
        ).status_code
        == 405
    )
    with Session(engine) as db:
        assert db.get(Player, item["id"]) is not None
        assert db.scalar(select(func.count()).select_from(AcademyEvent)) == 3


def test_search_effective_role_and_history_pagination(academy):
    client, engine, _ = academy
    item = register(academy).json()
    client.post(
        ROOT + f"/players/{item['id']}/role",
        json={"version": 1, "coach_confirmed_role": "bowler"},
        headers=headers(academy, "coach"),
    )
    assert (
        client.post(
            ROOT + "/players/search",
            json={"playing_role": "bowler"},
            headers=headers(academy),
        ).json()["total"]
        == 1
    )
    assert (
        client.post(
            ROOT + "/players/search", json={"q": "%"}, headers=headers(academy)
        ).json()["total"]
        == 0
    )
    assert (
        client.post(
            ROOT + "/players/search",
            json={"page": 2, "limit": 1},
            headers=headers(academy),
        ).json()["items"]
        == []
    )
    with Session(engine) as db:
        db.add_all(
            [
                AcademyEvent(
                    entity_type="player",
                    entity_id=item["id"],
                    actor="admin",
                    actor_user_id=1,
                    action="synthetic_history",
                    details={},
                )
                for _ in range(53)
            ]
        )
        db.commit()
    page = client.get(
        ROOT + f"/players/{item['id']}/history", headers=headers(academy)
    ).json()
    assert len(page["items"]) == 50 and page["before"]
    older = client.get(
        ROOT + f"/players/{item['id']}/history?before={page['before']}",
        headers=headers(academy),
    ).json()
    assert len(older["items"]) == 5 and older["before"] is None


def test_id_settings_and_calendar_age(academy, monkeypatch):
    monkeypatch.setattr(settings, "PLAYER_ID_PREFIX", "TEAM")
    monkeypatch.setattr(settings, "PLAYER_ID_MIN_DIGITS", 5)
    assert register(academy).json()["player_code"] == "TEAM-2025-00001"
    assert age_at(date(2012, 6, 1), date(2025, 5, 31)) == 12
    assert age_at(date(2012, 6, 1), date(2025, 6, 1)) == 13
    assert age_at(date(2012, 2, 29), date(2025, 2, 28)) == 12
    assert age_at(date(2012, 2, 29), date(2025, 3, 1)) == 13
