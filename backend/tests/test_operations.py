from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import AuthEvent, StaffSession, User
from app.models.academy import Batch, Player, batch_coaches
from app.models.operations import Attendance, RegisterEvent
from app.schemas.academy import academy_today
from app.staff_accounts import create_staff, revoke_user_sessions
from tests.test_academy import academy as academy  # noqa: PLC0414 -- export the shared pytest fixture
from tests.test_academy import headers, register

ROOT = "/api/v1/staff"


def attendance(player_id=1, **changes):
    return {
        "player_id": player_id,
        "attendance_date": "2025-02-01",
        "branch_id": 1,
        "batch_id": 1,
        "status": "present",
        "request_key": str(uuid4()),
        **changes,
    }


def fee(player_id=1, **changes):
    return {
        "player_id": player_id,
        "year": 2025,
        "month": 2,
        "status": "pending",
        "request_key": str(uuid4()),
        **changes,
    }


def post(context, kind, body, role="admin", status=201):
    response = context[0].post(
        ROOT + "/" + kind, json=body, headers=headers(context, role)
    )
    assert response.status_code == status, response.json()
    return response.json()


@pytest.mark.parametrize("kind,factory", [("attendance", attendance), ("fees", fee)])
def test_record_retry_versions_and_complete_history(academy, kind, factory):
    register(academy)
    body = factory()
    first = post(academy, kind, body)
    assert first["version"] == 1 and first["previous_status"] is None
    assert post(academy, kind, body, status=200)["id"] == first["id"]
    post(academy, kind, {**body, "request_key": str(uuid4())}, status=409)
    post(
        academy,
        kind,
        {**body, "status": "absent" if kind == "attendance" else "paid"},
        status=409,
    )
    path = ROOT + f"/{kind}/{first['id']}"
    change = {
        "version": 1,
        "status": "absent" if kind == "attendance" else "paid",
        "reason": "Verified synthetic correction",
        "request_key": str(uuid4()),
    }
    changed = academy[0].patch(path, json=change, headers=headers(academy))
    assert changed.status_code == 200
    assert (
        changed.json()["version"] == 2
        and changed.json()["previous_status"] == first["status"]
    )
    retry = academy[0].patch(path, json=change, headers=headers(academy))
    assert retry.status_code == 200 and retry.json()["version"] == 2
    assert (
        academy[0]
        .patch(
            path, json={**change, "request_key": str(uuid4())}, headers=headers(academy)
        )
        .status_code
        == 409
    )
    events = academy[0].get(path + "/history", headers=headers(academy)).json()["items"]
    assert len(events) == 2
    assert events[0]["actor_user_id"] == 1 and events[0]["actor"] == "admin"
    assert (
        events[0]["previous_status"] == first["status"]
        and events[0]["reason"] == change["reason"]
    )
    assert events[1]["previous_status"] is None
    with Session(academy[1]) as db:
        assert db.scalar(select(func.count()).select_from(RegisterEvent)) == 2
    assert academy[0].delete(path, headers=headers(academy)).status_code == 405


def test_attendance_all_coaches_but_fee_access_explicit(academy):
    register(academy)
    marked = post(academy, "attendance", attendance(), role="coach")
    fee_record = post(academy, "fees", fee())
    client = academy[0]
    for suffix in ("", f"/{fee_record['id']}", f"/{fee_record['id']}/history"):
        if suffix:
            assert (
                client.get(
                    ROOT + "/fees" + suffix, headers=headers(academy, "coach")
                ).status_code
                == 403
            )
        else:
            post(academy, "fees", fee(), role="coach", status=403)
    assert (
        client.post(
            ROOT + "/fees/search",
            json={"year": 2025, "month": 2},
            headers=headers(academy, "coach"),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            ROOT + f"/fees/{fee_record['id']}",
            json={
                "version": 1,
                "status": "paid",
                "reason": "Verified correction",
                "request_key": str(uuid4()),
            },
            headers=headers(academy, "coach"),
        ).status_code
        == 403
    )
    assert (
        client.get(
            ROOT + f"/attendance/{marked['id']}", headers=headers(academy, "coach")
        ).status_code
        == 200
    )
    with Session(academy[1]) as db:
        db.get(User, 2).can_manage_fees = True
        db.commit()
    assert (
        client.get(
            ROOT + f"/fees/{fee_record['id']}", headers=headers(academy, "coach")
        ).status_code
        == 200
    )
    assert (
        client.post(
            ROOT + "/enquiries/search", json={}, headers=headers(academy, "coach")
        ).status_code
        == 403
    )
    result = client.patch(
        ROOT + f"/fees/{fee_record['id']}",
        json={
            "version": 1,
            "status": "paid",
            "reason": "Actual synthetic verification",
            "request_key": str(uuid4()),
        },
        headers=headers(academy, "coach"),
    )
    assert result.status_code == 200 and result.json()["updated_by"] == 2
    with Session(academy[1]) as db:
        db.get(User, 2).can_manage_fees = False
        db.commit()
    assert (
        client.get(
            ROOT + f"/fees/{fee_record['id']}", headers=headers(academy, "coach")
        ).status_code
        == 403
    )


@pytest.mark.parametrize("kind,factory", [("attendance", attendance), ("fees", fee)])
def test_gateway_csrf_and_player_denial(academy, kind, factory):
    register(academy)
    response = academy[0].post(
        ROOT + "/" + kind, json=factory(), headers=headers(academy, "player")
    )
    assert response.status_code == 403
    assert (
        academy[0]
        .post(ROOT + "/" + kind, json=factory(), headers=headers(academy, csrf=False))
        .status_code
        == 403
    )
    assert academy[0].post(ROOT + "/" + kind, json=factory()).status_code in (401, 403)
    item = post(academy, kind, factory())
    for suffix in ("", "/history"):
        assert (
            academy[0]
            .get(
                ROOT + f"/{kind}/{item['id']}" + suffix,
                headers=headers(academy, "player"),
            )
            .status_code
            == 403
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"attendance_date": "2024-12-01"},
        {"attendance_date": (academy_today() + timedelta(days=1)).isoformat()},
        {"branch_id": 2},
        {"batch_id": 999},
        {"status": "unmarked"},
        {"status": "paid"},
        {"request_key": "bad"},
        {"extra": "forbidden"},
    ],
)
def test_attendance_validation(academy, changes):
    register(academy)
    post(academy, "attendance", attendance(**changes), status=422)
    with Session(academy[1]) as db:
        assert db.scalar(select(func.count()).select_from(Attendance)) == 0
        assert db.scalar(select(func.count()).select_from(RegisterEvent)) == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"month": 0},
        {"month": 13},
        {"year": 1899},
        {"year": 9999},
        {"month": 1, "year": 2024},
        {"status": "refunded"},
        {"amount": 100},
    ],
)
def test_fee_validation(academy, changes):
    register(academy)
    post(academy, "fees", fee(**changes), status=422)


def test_missing_entries_are_not_inferred_and_filters_use_historical_snapshots(academy):
    item = register(academy).json()
    empty = (
        academy[0]
        .post(
            ROOT + "/fees/search",
            json={"year": 2025, "month": 2},
            headers=headers(academy),
        )
        .json()
    )
    assert empty["total"] == 0 and empty["counts"] == {}
    saved = post(academy, "fees", fee())
    post(academy, "attendance", attendance())
    with Session(academy[1]) as db:
        p = db.get(Player, item["id"])
        p.branch_id = 2
        p.batch_id = None
        p.coach_confirmed_role = "bowler"
        p.status = "inactive"
        db.execute(delete(batch_coaches).where(batch_coaches.c.batch_id == 1))
        db.commit()
    query = {
        "year": 2025,
        "month": 2,
        "branch_id": 1,
        "batch_id": 1,
        "playing_role": "batter",
        "coach_id": 2,
        "min_age": 12,
        "max_age": 12,
        "status": "pending",
    }
    result = (
        academy[0]
        .post(ROOT + "/fees/search", json=query, headers=headers(academy))
        .json()
    )
    assert result["total"] == 1 and result["items"][0]["id"] == saved["id"]
    assert result["counts"] == {"pending": 1}
    new = post(academy, "fees", fee(month=3))
    assert (
        new["branch_id"] == 2
        and new["batch_id"] is None
        and new["age_at_cutoff"] is None
        and new["playing_role"] == "bowler"
        and new["coach_ids"] == []
    )
    post(academy, "attendance", attendance(attendance_date="2025-02-02"), status=422)
    events = (
        academy[0]
        .get(ROOT + f"/fees/{saved['id']}/history", headers=headers(academy))
        .json()["items"]
    )
    assert (
        events[0]["context"]["branch_id"] == 1
        and events[0]["context"]["age_at_cutoff"] == 12
    )
    historical = (
        academy[0]
        .post(
            ROOT + "/attendance/search",
            json={"date_from": "2025-02-01", "date_to": "2025-02-01", "branch_id": 1},
            headers=headers(academy),
        )
        .json()
    )
    assert historical["total"] == 1


@pytest.mark.parametrize("kind,factory", [("attendance", attendance), ("fees", fee)])
def test_correction_guards_and_immutable_context(academy, kind, factory):
    register(academy)
    saved = post(academy, kind, factory())
    path = ROOT + f"/{kind}/{saved['id']}"
    change = {
        "version": 1,
        "status": "absent" if kind == "attendance" else "paid",
        "request_key": str(uuid4()),
        "reason": "Verified correction",
    }
    for invalid in (
        {**change, "reason": " "},
        {**change, "player_id": 2},
        {**change, "branch_id": 2},
        {**change, "status": saved["status"]},
    ):
        assert (
            academy[0].patch(path, json=invalid, headers=headers(academy)).status_code
            == 422
        )
    with Session(academy[1]) as db:
        db.get(Player, 1).status = "inactive"
        db.get(Batch, 1).is_active = False
        db.commit()
    assert (
        academy[0].patch(path, json=change, headers=headers(academy)).status_code == 200
    )


def test_request_key_reuse_rolls_back_whole_other_record(academy):
    register(academy)
    key = str(uuid4())
    post(academy, "fees", fee(request_key=key))
    post(academy, "attendance", attendance(request_key=key), status=409)
    with Session(academy[1]) as db:
        assert db.scalar(select(func.count()).select_from(Attendance)) == 0


def test_search_validation_pagination_wildcards_and_history_cursor(academy):
    register(academy)
    record = post(academy, "attendance", attendance())
    path = ROOT + f"/attendance/{record['id']}"
    for index in range(52):
        change = {
            "version": index + 1,
            "status": "absent" if index % 2 == 0 else "present",
            "reason": "Synthetic history cursor test",
            "request_key": str(uuid4()),
        }
        assert (
            academy[0].patch(path, json=change, headers=headers(academy)).status_code
            == 200
        )
    page = academy[0].get(path + "/history", headers=headers(academy)).json()
    older = (
        academy[0]
        .get(path + f"/history?before={page['before']}", headers=headers(academy))
        .json()
    )
    assert (
        len(page["items"]) == 50
        and len(older["items"]) == 3
        and older["before"] is None
    )
    assert not {row["id"] for row in page["items"]} & {
        row["id"] for row in older["items"]
    }
    for body in (
        {"date_from": "2025-02-02", "date_to": "2025-02-01"},
        {"date_from": "2020-01-01", "date_to": "2025-01-01"},
    ):
        assert (
            academy[0]
            .post(ROOT + "/attendance/search", json=body, headers=headers(academy))
            .status_code
            == 422
        )
    search = (
        academy[0]
        .post(
            ROOT + "/attendance/search",
            json={"date_from": "2025-02-01", "date_to": "2025-02-01", "q": "%"},
            headers=headers(academy),
        )
        .json()
    )
    assert search["total"] == 0
    assert (
        academy[0]
        .post(
            ROOT + "/fees/search",
            json={"year": 2025, "month": 2, "min_age": 12, "max_age": 10},
            headers=headers(academy),
        )
        .status_code
        == 422
    )


def test_fee_delegation_creation_and_session_revocation_tool(academy):
    with Session(academy[1]) as db:
        coach = create_staff(
            db,
            "synthetic_fee_coach",
            "synthetic long account passphrase",
            "coach",
            fees=True,
        )
        assert coach.can_manage_fees and not coach.can_manage_enquiries
        coach = db.get(User, 2)
        coach.can_manage_fees = True
        revoke_user_sessions(db, coach, "local_fee_access")
        db.commit()
        assert (
            db.scalar(select(StaffSession).where(StaffSession.user_id == 2)).revoked_at
            is not None
        )
        assert db.scalar(
            select(AuthEvent.id).where(AuthEvent.action == "local_fee_access")
        )
    assert (
        academy[0].get(ROOT + "/auth/me", headers=headers(academy, "coach")).status_code
        == 401
    )
