# Development audit and continuation

## Baseline

The repository originally contained a Next.js starter page, three FastAPI
infrastructure endpoints, MySQL configuration, User/Role ORM models, an Alembic
environment without migration revisions, and two endpoint tests. Business API,
schema and service directories were placeholders. Infrastructure folders did not
represent configured deployment services.

That baseline is now extended with a public website and an independent admission
enquiry module. No original user model fields or relationships were discarded.

## Current endpoint inventory

| Service | Method | Route | Function |
| --- | --- | --- | --- |
| FastAPI | GET | `/` | Application welcome |
| FastAPI | GET | `/health` | Application health |
| FastAPI | GET | `/health/database` | Database readiness; failure returns 503 |
| FastAPI | POST | `/api/v1/admissions/enquiries` | Validated persistent enquiry write; server gateway key required |
| Next.js | POST | `/api/enquiries` | Same-origin public gateway; secret remains server-side |

There are four custom backend endpoints, plus the frontend gateway. Generated
OpenAPI/Swagger routes are not counted as business endpoints. No public enquiry
list or detail endpoint exists. Registered-player APIs are not implemented.

## Implementation and boundaries

- Twelve public pages: the eleven requested academy pages plus the privacy notice.
- Explicit routes replace the broad dynamic segment and fix HTTP 404 handling.
- `src/lib/academy.ts` centralises confirmed identity and placeholder copy.
- The enquiry module owns its records, event history and rate counters.
- Revisions 0001 and 0002 have been applied to the verified empty local MySQL database.
- The operator CLI uses trusted local OS/database access, not an unprotected web
  dashboard. Its actor label is not an authenticated identity. The next phase
  must introduce JWT/RBAC before routine staff portal access is granted.
- Enquiry → trial discussion → registration is a workflow description. Saving
  or updating an enquiry never accepts an admission or creates a player account.

## Verification evidence

- Production build and frontend ESLint pass.
- Backend Ruff check passes using the backend working directory.
- Isolated backend tests cover receipts, persistence, consent, invalid fields,
  retry/conflict behaviour, rate limits, oversized bodies, forbidden public
  reads, gateway/database failures, follow-up history and database health.
- `alembic check` reports no schema/model differences.
- `scripts/check-public-workflow.py` passes against the live local Next.js,
  FastAPI and MySQL services. It checks twelve pages, metadata/robots, three
  unknown URLs, validation and origin/size failures, concurrent duplicate-safe
  writes, 429 responses and follow-up history without account creation.
- The synthetic records created by that check are removed in a scoped cleanup.

The MySQL concurrency check found counter lock contention that the SQLite tests
did not expose. MySQL counter creation now uses an upsert to acquire the required
lock directly. Expired-counter cleanup is a separate local maintenance operation.

## Honest remaining limits

### Staff authentication update

Migration 0003 adds hashed rotating refresh sessions, consumed-token history,
auth audit events, explicit coach enquiry access, verified enquiry actors and
optimistic update versions. FastAPI enforces current permissions and revocation;
Next.js stores access and refresh tokens in HttpOnly cookies and strips them from
browser JSON. The staff portal supports enquiry search, detail, history, updates
and own-session management. The local account tool uses hidden password prompts.

36 isolated tests, the production build and lint pass. A real MySQL HTTP test
through the cookie gateway passed and removed its synthetic user/data afterwards.
The browser is now available: mobile and desktop sign-in layouts were reviewed.
The user subsequently explicitly approved a temporary admin browser fixture.
Signed-in desktop/mobile interaction, filtering, follow-ups, stale-edit protection,
pagination, session renewal/revocation and cross-tab logout were checked. UI
focus, stale-response handling, singular counts, last-page recovery and the
logged-out search response were fixed and rechecked. The temporary admin and its
25 synthetic enquiries, histories and sessions were removed and cleanup verified.

See [the authentication design](authentication-and-staff-portal.md) for the current
API inventory and setup; the baseline inventory above describes the prior milestone.

The original browser attachment failure was resolved during the authentication
milestone. Desktop/mobile sign-in layout, invalid-login handling and unauthenticated
portal redirection were checked in the browser. Signed-in staff review is now
complete as documented above. Other public-page visual review
is not claimed complete. HTTP checks do not replace visual review.

Academy assets, contacts, schedules, programme details, fees and approval rules
remain unverified. The local preview asks for synthetic test data until the
academy approves contact/privacy/retention arrangements. The website still
requests no indexing. Local staff authentication is implemented; HTTPS hosting,
backups, monitoring, notifications, AI and public deployment remain unconfigured.

The existing ESLint 10 toolchain is retained and pinned. Some transitive Next.js
lint plugins still declare older peer ranges; lint passes and npm reported no
vulnerabilities after installation. No framework upgrade was performed.
Starlette's deprecated HTTPX TestClient fallback was replaced with its documented
HTTPX2 dependency; the new HTTPX2, HTTPcore2 and truststore versions are pinned.

Use the [admission runbook](admissions-runbook.md) for exact setup, test and
operator commands. Future modules remain in the order defined by the master prompt.
