from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.enquiries import update_status
from app.main import app
from app.models import AdmissionEnquiry, EnquiryEvent, EnquiryRateBucket, User

KEY = "test-gateway-key-with-at-least-32-characters"


@pytest.fixture
def context(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "ADMISSIONS_GATEWAY_KEY", SecretStr(KEY))

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as client:
        yield client, engine
    app.dependency_overrides.clear()
    engine.dispose()


def payload(**changes):
    return {
        "submission_key": str(uuid4()),
        "contact_name": "Test Guardian",
        "email": "guardian@example.com",
        "phone": "+91 90000 00000",
        "preferred_branch": "Wadia Park",
        "message": "Please share programme information.",
        "adult_contact_consent": True,
        "website": "",
        **changes,
    }


def submit(client, data):
    return client.post(
        "/api/v1/admissions/enquiries", json=data, headers={"X-Admissions-Key": KEY}
    )


def test_persistence_receipt_and_idempotent_retry(context):
    client, engine = context
    data = payload()
    first = submit(client, data)
    assert first.status_code == 201
    assert first.headers["cache-control"] == "no-store"
    assert "email" not in first.json()
    assert submit(client, data).json() == first.json()
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdmissionEnquiry)) == 1
        assert db.scalar(select(func.count()).select_from(User)) == 0
        item = db.get(AdmissionEnquiry, first.json()["reference"])
        assert item.phone == "+919000000000"
        assert item.status == "new"
        assert item.consent_version == "enquiry-v1"
        assert db.scalar(select(func.count()).select_from(EnquiryEvent)) == 1
    conflict = submit(client, {**data, "message": "Changed enquiry"})
    assert conflict.status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"contact_name": " "},
        {"email": "invalid"},
        {"phone": "hello"},
        {"preferred_branch": "Invented branch"},
        {"adult_contact_consent": False},
        {"adult_contact_consent": 1},
        {"message": "x" * 1001},
        {"website": "spam"},
        {"unexpected": "field"},
    ],
)
def test_invalid_input_is_not_saved(context, changes):
    client, engine = context
    response = submit(client, payload(**changes))
    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdmissionEnquiry)) == 0


def test_gateway_and_private_routes(context):
    client, _ = context
    assert (
        client.post("/api/v1/admissions/enquiries", json=payload()).status_code == 403
    )
    assert (
        client.post(
            "/api/v1/admissions/enquiries",
            json=payload(),
            headers={"X-Admissions-Key": "wrong"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admissions/enquiries").status_code == 405
    assert client.get("/api/v1/admissions/enquiries/private-id").status_code == 404


def test_rate_limit_is_persistent_and_retry_still_works(context):
    client, engine = context
    first = payload()
    for data in [first, payload(), payload()]:
        assert submit(client, data).status_code == 201
    response = submit(client, payload())
    assert response.status_code == 429
    assert 1 <= int(response.headers["retry-after"]) <= 900
    assert submit(client, first).status_code == 201
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(AdmissionEnquiry)) == 3
        assert db.scalar(select(func.count()).select_from(EnquiryRateBucket)) == 2


def test_body_limit(context):
    client, _ = context
    response = client.post(
        "/api/v1/admissions/enquiries",
        content="x" * 8193,
        headers={"Content-Type": "application/json", "X-Admissions-Key": KEY},
    )
    assert response.status_code == 413


def test_unavailable_gateway(context, monkeypatch):
    client, _ = context
    monkeypatch.setattr(settings, "ADMISSIONS_GATEWAY_KEY", SecretStr(""))
    assert submit(client, payload()).status_code == 503


def test_staff_followup_has_history_and_does_not_register(context):
    client, engine = context
    reference = submit(client, payload()).json()["reference"]
    with Session(engine) as db:
        for status in ("contacted", "trial_scheduled", "trial_completed", "closed"):
            update_status(
                db, reference, status, "Test operator", "Synthetic follow-up note"
            )
        assert db.get(AdmissionEnquiry, reference).status == "closed"
        events = list(
            db.scalars(
                select(EnquiryEvent)
                .where(EnquiryEvent.enquiry_reference == reference)
                .order_by(EnquiryEvent.id)
            )
        )
        assert len(events) == 5
        assert events[-1].previous_status == "trial_completed"
        assert db.scalar(select(func.count()).select_from(User)) == 0
        with pytest.raises(ValueError):
            update_status(
                db, reference, "registered", "Test operator", "Do not register"
            )


def test_database_failure_returns_503(context, monkeypatch):
    client, _ = context
    import app.api.admissions as module

    def failure(*args):
        raise OperationalError("synthetic", {}, Exception("unavailable"))

    monkeypatch.setattr(module, "save_enquiry", failure)
    response = submit(client, payload())
    assert response.status_code == 503
    assert "synthetic" not in response.text


def test_database_health_failure_is_not_healthy(context, monkeypatch):
    client, _ = context
    import app.main as module

    def failure():
        raise OperationalError("synthetic", {}, Exception("unavailable"))

    monkeypatch.setattr(module.engine, "connect", failure)
    response = client.get("/health/database")
    assert response.status_code == 503
    assert response.json()["status"] == "disconnected"
