"""Exercise the real local staff gateway with an ephemeral account and synthetic enquiry.

Credentials stay in memory; this script removes only records it created.
"""
import copy
import json
import secrets
import sys
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.models import AdmissionEnquiry, AuthEvent, EnquiryEvent, StaffSession, User
from app.staff_accounts import create_staff

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:3100"
marker = uuid4().hex[:20]
username = f"synthetic_{marker}"
password = secrets.token_urlsafe(40)
email = f"portal-{marker}@example.com"
jar = CookieJar()
opener = build_opener(HTTPCookieProcessor(jar))
user_id = None


def cookie(name):
    return next((item for item in jar if item.name == name), None)


def request(path, method="GET", body=None, *, csrf=True, origin=BASE):
    headers = {"Origin": origin, "Content-Type": "application/json"}
    if csrf and cookie("ssca_csrf"):
        headers["X-CSRF-Token"] = cookie("ssca_csrf").value
    encoded = body.encode() if isinstance(body, str) else json.dumps(body or {}).encode() if method != "GET" else None
    req = Request(BASE + path, method=method, data=encoded, headers=headers)
    try:
        response = opener.open(req, timeout=30)
    except HTTPError as error:
        response = error
    with response:
        text = response.read().decode()
        data = json.loads(text) if response.headers.get("Content-Type", "").startswith("application/json") else text
        return response.status, response.headers, data


try:
    with SessionLocal() as db:
        user_id = create_staff(db, username, password, "admin").id
    for path in ("/staff", "/staff/login"):
        status, _, html = request(path)
        assert status == 200 and username not in html and email not in html
    assert request("/api/staff/enquiries")[0] == 401
    assert request("/api/staff/enquiries/search", "POST", {}, csrf=False)[0] == 401
    assert request("/api/staff/toString")[0] == 404
    assert request("/api/staff/auth/login", "POST", {"username": username, "password": password}, origin="https://other.example")[0] == 403
    assert request("/api/staff/auth/login", "POST", "x" * 8193)[0] == 413
    assert request("/api/staff/auth/login", "POST", {"username": username, "password": "wrong"})[0] == 401
    result = request("/api/staff/auth/login", "POST", {"username": username, "password": password})
    assert result[0] == 200 and set(result[2]) == {"user"}
    assert result[2]["user"]["id"] == user_id
    for name in ("ssca_access", "ssca_refresh"):
        assert cookie(name) and cookie(name).has_nonstandard_attr("HttpOnly")
        assert cookie(name)._rest.get("SameSite", "").lower() == "strict"
    assert cookie("ssca_refresh").path == "/api/staff/auth"
    assert cookie("ssca_csrf") and not cookie("ssca_csrf").has_nonstandard_attr("HttpOnly")
    probe = Request(BASE + "/api/staff/enquiries")
    jar.add_cookie_header(probe)
    assert "ssca_refresh=" not in (probe.get_header("Cookie") or "")
    assert request("/api/staff/auth/me")[2]["username"] == username
    assert request("/api/staff/enquiries/search", "POST", {}, csrf=False)[0] == 403
    print("PASS: login, generic credential failure, origin/body limits and HttpOnly/path-scoped cookies; no tokens in browser JSON")

    enquiry = {"submission_key": str(uuid4()), "contact_name": "Synthetic portal enquiry", "email": email, "preferred_branch": "Wadia Park", "message": "Synthetic test, not a real applicant", "adult_contact_consent": True, "website": ""}
    saved = request("/api/enquiries", "POST", enquiry)
    assert saved[0] == 201, saved[0]
    reference = saved[2]["reference"]
    search = request("/api/staff/enquiries/search", "POST", {"q": email, "branch": "Wadia Park"})
    assert search[0] == 200 and search[2]["total"] == 1
    detail = request(f"/api/staff/enquiries/{reference}")[2]
    change = {"version": detail["version"], "status": "contacted", "note": "Synthetic staff follow-up."}
    assert request(f"/api/staff/enquiries/{reference}", "PATCH", change, csrf=False)[0] == 403
    assert request(f"/api/staff/enquiries/{reference}", "PATCH", change, origin="https://other.example")[0] == 403
    updated = request(f"/api/staff/enquiries/{reference}", "PATCH", change)
    assert updated[0] == 200
    assert updated[2]["history"][-1]["actor_user_id"] == user_id
    assert updated[2]["history"][-1]["actor"] == username
    assert request(f"/api/staff/enquiries/{reference}", "PATCH", change)[0] == 409
    assert request("/api/staff/enquiries/search", "POST", {"status": "closed", "q": email})[2]["total"] == 0
    print("PASS: protected MySQL search, details, CSRF checks, version conflict and authenticated enquiry history")

    old_refresh = copy.copy(cookie("ssca_refresh"))
    with SessionLocal() as db:
        session = db.scalar(select(StaffSession).where(StaffSession.user_id == user_id, StaffSession.revoked_at.is_(None)))
        assert session.refresh_hash != old_refresh.value
        assert db.get(User, user_id).password_hash.startswith("$argon2id$")
    jar.clear(cookie("ssca_access").domain, cookie("ssca_access").path, "ssca_access")
    assert request("/api/staff/auth/me")[0] == 401
    assert request("/api/staff/auth/refresh", "POST")[0] == 200
    assert cookie("ssca_refresh").value != old_refresh.value
    assert request("/api/staff/auth/me")[0] == 200
    jar.set_cookie(old_refresh)
    assert request("/api/staff/auth/refresh", "POST")[0] == 401
    assert request("/api/staff/auth/me")[0] == 401
    print("PASS: cookie renewal, hashed server storage, refresh rotation and replay-triggered session revocation")

    assert request("/api/staff/auth/login", "POST", {"username": username, "password": password})[0] == 200
    sessions = request("/api/staff/auth/sessions")[2]
    assert any(item["current"] for item in sessions)
    assert request("/api/staff/auth/sessions/revoke", "POST", {"session_id": None}, csrf=False)[0] == 403
    assert request("/api/staff/auth/sessions/revoke", "POST", {"session_id": None})[2]["signed_out"]
    assert request("/api/staff/enquiries")[0] == 401
    assert request("/api/staff/auth/login", "POST", {"username": username, "password": password})[0] == 200
    assert request("/api/staff/auth/logout", "POST")[0] == 200
    assert request("/api/staff/auth/me")[0] == 401
    assert request("/api/staff/enquiries/search", "POST", {}, csrf=False)[0] == 401
    print("PASS: session listing, sign-out everywhere, logout and immediate access revocation")
finally:
    with SessionLocal() as db:
        references = list(db.scalars(select(AdmissionEnquiry.reference).where(AdmissionEnquiry.email == email)))
        if references:
            db.execute(delete(EnquiryEvent).where(EnquiryEvent.enquiry_reference.in_(references)))
            db.execute(delete(AdmissionEnquiry).where(AdmissionEnquiry.reference.in_(references), AdmissionEnquiry.email == email))
        if user_id:
            db.execute(delete(AuthEvent).where(AuthEvent.user_id == user_id))
            db.execute(delete(User).where(User.id == user_id, User.username == username))
        db.commit()
    print("Ephemeral test account and its synthetic enquiry/session records removed; no credentials printed.")
