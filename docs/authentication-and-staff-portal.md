# Authentication and staff enquiry portal

## Browser token-storage design

The browser stores the access JWT and opaque refresh token in host-only
HttpOnly cookies, not localStorage, sessionStorage or JavaScript state.
Next.js Route Handlers read these cookies and forward credentials to FastAPI.
The gateway never returns access or refresh tokens in its browser-facing JSON.
The public admission form remains independent of authentication.

| Cookie | HttpOnly | Path | Lifetime | Purpose |
| --- | --- | --- | --- | --- |
| `ssca_access` | Yes | `/` | 15 minutes by default | Short-lived JWT forwarded as a Bearer token |
| `ssca_refresh` | Yes | `/api/staff/auth` | Up to 7 days, absolute | Rotating opaque renewal token |
| `ssca_csrf` | No | `/` | Remaining session lifetime | Non-authentication token copied into a request header |

All cookies use SameSite=Strict and omit Domain. Secure is enabled for HTTPS.
Plain HTTP is allowed only for loopback development hosts. For real deployment,
configure `NEXT_PUBLIC_SITE_URL` with the approved HTTPS origin; non-loopback
HTTP is refused by the staff gateway. The JWT signing secret exists only in the
backend environment; the separate staff gateway secret exists in both servers'
ignored environment files. Neither is public configuration.

HttpOnly reduces token exposure to JavaScript; it does not make an application
immune to XSS or stop malicious same-origin scripts from acting as the user.
React renders notes as text, and the portal does not use raw HTML rendering.
Deployment CSP, dependency maintenance and wider security review remain required.

## Request and session validation

- Browser writes require an exact same-origin Origin header. Login uses this
  protection even before a session exists.
- Other browser writes also require an X-CSRF-Token matching the CSRF cookie.
  FastAPI checks its hash against the authenticated database session.
- The readable CSRF cookie is not an authentication credential. The access and
  refresh cookies remain HttpOnly.
- FastAPI fixes the allowed JWT algorithm to HS256 and verifies the signature,
  issuer, audience, type and required timestamp/identity claims using PyJWT.
- Every protected request checks the database session, its absolute expiry,
  revocation, the active user and current permissions. Authorization is not
  taken from browser UI state or stale JWT role claims.
- Passwords are hashed using the established Argon2id implementation. Accounts
  use a locally entered unique passphrase of 15–128 characters. No public account
  signup, default password or chat-supplied password is introduced.
- Login failures are generic and counted in persistent rate buckets: five
  attempts per username and 100 total per 15-minute window. Failed attempts
  consume slots and generate audit events without storing submitted passwords.

Refresh tokens are random opaque values; only hashes are stored. A refresh takes
a row lock, records the consumed token hash and installs a new token hash.
Reusing a consumed token revokes that entire session, including its JWT access.
An unknown random token does not revoke a legitimate session. Refresh does not
extend the absolute session expiry. Logout and session revocation change server
state and clear browser cookies; deleting cookies alone is not the logout design.

The browser client automatically renews after an expired access token and retries
the rejected request once. It coordinates refreshes within a tab and uses Web
Locks to serialize rotation across tabs on supporting browsers. On browsers
without Web Locks, overlapping multi-tab refreshes can fail closed and require
sign-in again. A network interruption after rotation may also require sign-in
again; an already consumed token is never silently accepted for convenience.

## Permissions and staff workflow

Admins can manage enquiries. Coaches need the explicit `can_manage_enquiries`
permission. Players and coaches without that permission are denied, including
direct API calls. This permission concerns prospective applicants and does not
change the master's registered-player access rules.

The portal at `/staff` provides:

- Name/email/reference search using a JSON request body rather than a URL.
- Branch and status filters, pagination, loading, empty and error states.
- Enquiry contact details and the existing consent record.
- Status and follow-up notes, with the authenticated user ID and username.
- Append-only follow-up history; old local operator entries remain labelled.
- Version-checked updates: stale edits return HTTP 409 and require reload.
- Own-session listing, per-session revocation, sign-out everywhere and logout.

The HTML shell has no private enquiry data. Protected data is requested only
after the API validates the session. Hiding or redirecting a page is not the
permission boundary. Staff responses use no-store/private cache controls.

Enquiry statuses do not create a player, approve an admission, confirm a booking
or infer final academy admission rules.

## Local setup and first real account

In PowerShell at `C:\Projects\SSCA`, configure secrets without printing them:

```powershell
& backend/.venv/Scripts/python.exe scripts/configure-local-auth.py
```

Then in PowerShell at `C:\Projects\SSCA\backend`:

```powershell
& ./.venv/Scripts/python.exe -m alembic upgrade head
& ./.venv/Scripts/python.exe -m alembic check
& ./.venv/Scripts/python.exe -m app.staff_accounts create --username admin --role admin
```

The final command prompts for a passphrase twice without displaying it. Choose it
locally; do not paste it into chat. Existing accounts are never overwritten by
`create`. No permanent real account or known default password is created by tests.
The test workflow uses a unique ephemeral account and removes it afterwards.

Create a coach with delegated enquiry access when the academy authorises it:

```powershell
& ./.venv/Scripts/python.exe -m app.staff_accounts create --username coach.example --role coach --enquiries
```

The example username is a placeholder, not an invented coach identity. Omit
`--enquiries` for a coach who should not access enquiries.

Restart FastAPI and Next.js after changing environment variables. Use the run
commands in [the admission runbook](admissions-runbook.md), then visit
`http://127.0.0.1:3100/staff/login`. The chosen username and passphrase are the
credentials. A successful sign-in opens the enquiry portal.

## Account lifecycle

These are trusted local administrator commands, not unprotected HTTP endpoints:

```powershell
& ./.venv/Scripts/python.exe -m app.staff_accounts reset-password --username coach.example
& ./.venv/Scripts/python.exe -m app.staff_accounts deactivate --username coach.example
& ./.venv/Scripts/python.exe -m app.staff_accounts revoke-sessions --username coach.example
& ./.venv/Scripts/python.exe -m app.staff_accounts enquiry-access --username coach.example --allow no
```

Use an actual account name locally. Password resets, deactivation, explicit
revocation and permission changes revoke existing sessions. Deactivation retains
historical contributions. `activate` restores account eligibility but does not
restore revoked sessions. In the portal, every user can manage only their own
sessions. A full web account/role-management interface remains a later task.

Expired rate counters and old revoked/expired session history need a production
retention policy and scheduled maintenance. Do not delete audit records or
consumed token hashes of a still-active session: they support reuse detection.

## API inventory

All routes below are under `/api/v1/staff` and require the server gateway key.
Private reads also require an access token; private writes require CSRF validation.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `/auth/login` | Staff credentials to a new session; browser gets cookies through Next.js |
| POST | `/auth/refresh` | Rotate renewal token within the session's absolute lifetime |
| POST | `/auth/logout` | Revoke session and clear browser cookies |
| GET | `/auth/me` | Current identity and current enquiry permission |
| GET | `/auth/sessions` | Own active sessions |
| POST | `/auth/sessions/revoke` | Revoke one own session or all own sessions |
| GET | `/enquiries` | Filtered, bounded enquiry listing |
| POST | `/enquiries/search` | Body-based private search used by the portal |
| GET | `/enquiries/{reference}` | Details and history |
| PATCH | `/enquiries/{reference}` | Version-checked, attributed follow-up |

Next.js exposes only an allowlist through `/api/staff/...`; it does not proxy
arbitrary backend paths or accept credentials from browser JSON for refresh.
Backend token JSON is a server-to-server response and is stripped by the gateway.
Both applications must remain on trusted networking and HTTPS for deployment.

## Tests

In the backend directory:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& ./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
& ./.venv/Scripts/python.exe -m ruff check app tests alembic/versions
```

With both servers running, from the project root:

```powershell
& backend/.venv/Scripts/python.exe scripts/check-staff-workflow.py
& backend/.venv/Scripts/python.exe scripts/check-public-workflow.py
```

The staff integration check creates synthetic credentials in memory, checks real
cookie headers, CSRF/origin failures, MySQL follow-up history, rotation/reuse,
session revocation and logout, and removes its own synthetic data. Credentials
and token values are not printed. It never sends email or external messages.

The HTTP integration check passed and removed its own account. The user then
explicitly approved a separate temporary admin for signed-in browser review.
That review covered desktop/mobile layout, combined filters, follow-up history,
stale-edit conflicts, pagination and last-page recovery, automatic renewal,
session revocation, logout and cross-tab sign-out everywhere. The temporary admin
and all its synthetic records were removed and cleanup verified in MySQL.
See [browser verification evidence](staff-browser-verification.md) for details.

## References checked

- [FastAPI JWT and password-hashing guidance](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [OWASP session-management guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- Installed Next.js 16.5.3 documentation: Route Handlers and asynchronous cookies.
