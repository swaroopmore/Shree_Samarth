"""Local integration check with synthetic data only; removes its own enquiries.

Run from the project root with backend/.venv/Scripts/python.exe while both servers run.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import delete, func, select

from app.core.database import SessionLocal
from app.enquiries import update_status
from app.models import AdmissionEnquiry, EnquiryEvent, User

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:3100"
marker = uuid4().hex
email = f"synthetic-{marker}@example.com"
references = set()


def request(path, method="GET", data=None, origin=BASE, content_type="application/json"):
    body = data.encode() if isinstance(data, str) else json.dumps(data).encode() if data is not None else None
    req = Request(BASE + path, method=method, data=body, headers={"Origin": origin, "Content-Type": content_type})
    try:
        response = urlopen(req, timeout=30)
    except HTTPError as error:
        response = error
    with response:
        raw = response.read().decode()
        return response.status, response.headers, raw


try:
    for slug in ("", "about", "coaches", "programmes", "facilities", "locations", "achievements", "gallery", "matches", "admissions", "contact", "privacy"):
        status, _, html = request("/" + slug)
        assert status == 200 and 'id="main-content"' in html, (slug, status)
        assert "<h1" in html and "noindex" in html, slug
    for path in ("/not-a-real-page", "/missing/nested/page", "/toString"):
        assert request(path)[0] == 404, path
    assert "Disallow: /" in request("/robots.txt")[2]
    print("PASS: 12 public pages, metadata, robots and three genuine HTTP 404 responses")

    with SessionLocal() as db:
        user_count = db.scalar(select(func.count()).select_from(User))
    data = {"submission_key": str(uuid4()), "contact_name": "Synthetic workflow check", "email": email, "phone": None, "preferred_branch": "Not sure yet", "message": "Synthetic integration check; not an actual admission enquiry.", "adult_contact_consent": True, "website": ""}
    assert request("/api/enquiries", "POST", data, origin="https://untrusted.example")[0] == 403
    assert request("/api/enquiries", "POST", data, content_type="text/plain")[0] == 415
    assert request("/api/enquiries", "POST", "x" * 8193)[0] == 413
    assert request("/api/enquiries", "POST", "{")[0] == 400
    invalid = request("/api/enquiries", "POST", {**data, "email": "invalid"})
    assert invalid[0] == 422 and '"input"' not in invalid[2]
    print("PASS: origin, content type, size and field validation through the website gateway")

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = list(pool.map(lambda _: request("/api/enquiries", "POST", data), range(2)))
    for status, headers, body in attempts:
        assert status == 201, (status, body)
        assert headers["Cache-Control"] == "no-store"
        receipt = json.loads(body)
        assert set(receipt) == {"reference", "status", "message"}
        references.add(receipt["reference"])
    assert len(references) == 1
    reference = next(iter(references))
    assert request("/api/enquiries", "POST", data)[0] == 201
    assert request("/api/enquiries", "POST", {**data, "message": "Changed details"})[0] == 409
    for _ in range(2):
        status, _, body = request("/api/enquiries", "POST", {**data, "submission_key": str(uuid4())})
        assert status == 201, (status, body)
        references.add(json.loads(body)["reference"])
    limited = request("/api/enquiries", "POST", {**data, "submission_key": str(uuid4())})
    assert limited[0] == 429 and int(limited[1]["Retry-After"]) > 0
    assert request("/api/enquiries", "POST", data)[0] == 201
    print("PASS: MySQL persistence, concurrent duplicate-safe retries, conflict and rate-limit responses")

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AdmissionEnquiry).where(AdmissionEnquiry.email == email)) == 3
        for state in ("contacted", "trial_scheduled", "trial_completed", "closed"):
            update_status(db, reference, state, "Synthetic integration operator", "Synthetic follow-up history check")
        assert db.scalar(select(func.count()).select_from(EnquiryEvent).where(EnquiryEvent.enquiry_reference == reference)) == 5
        assert db.scalar(select(func.count()).select_from(User)) == user_count
    print("PASS: complete local follow-up history without creating player/user accounts")
finally:
    # Scope cleanup to this run's unique synthetic email; do not touch real enquiries.
    with SessionLocal() as db:
        owned = list(db.scalars(select(AdmissionEnquiry.reference).where(AdmissionEnquiry.email == email)))
        if owned:
            db.execute(delete(EnquiryEvent).where(EnquiryEvent.enquiry_reference.in_(owned)))
            db.execute(delete(AdmissionEnquiry).where(AdmissionEnquiry.reference.in_(owned), AdmissionEnquiry.email == email))
            db.commit()
    print("Synthetic enquiry records cleaned up.")
