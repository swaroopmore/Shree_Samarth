# Public website and admission enquiry operations

## What is implemented

The public website has eleven academy pages plus an enquiry privacy notice.
Explicit routes make unknown URLs return HTTP 404. Branding is provisional;
unknown academy facts and photographs remain visibly marked placeholders.
No establishment year, facilities, achievements, coach credentials, schedules,
fees or contact details have been invented.

The form collects an adult contact's name, email, optional phone number, preferred
branch and optional message. It records consent version `enquiry-v1` and the UTC
submission time. It never creates a user or registered player account.

Browser → same-origin `POST /api/enquiries` → FastAPI
`POST /api/v1/admissions/enquiries` → MySQL. The Next.js server adds a server-only
gateway key; it is not sent to the browser. There is no public list or enquiry
detail API. This gateway key is not staff authentication or a replacement for
the later JWT/RBAC module.

The response contains a reference number and acknowledgement only. Network
retries using the same submission key and details return the same reference.
Changing details with a previously used key returns 409. Refreshing the page
loses the in-memory key; duplicates across page refreshes are not deduplicated.

Request bodies are limited to 8 KiB at both servers. The form has a honeypot,
schema validation and persistent database rate counters: three new enquiries
per email per 15-minute UTC window and 120 overall per window. Successful retries
do not require a new rate slot. Rotating addresses and invalid traffic still need
deployment-level abuse controls before launch. Counters store keyed hashes,
not raw email addresses. Expired counters are removed using the local maintenance
command below; they are not counted in later windows.

SQL parameter logging is disabled. Responses do not echo submitted personal data
in errors, and enquiry responses request no caching. No email, WhatsApp, SMS or
AI integration is called. The success screen explicitly says no automated email
is sent.

## Local setup and run

Use PowerShell in `C:\Projects\SSCA`. The root `.env` must already contain the
local database settings; use `.env.example` as a template and configure secrets
locally. Never paste them into chat. The following command generates matching
server-only keys in ignored environment files without displaying them:

```powershell
& backend/.venv/Scripts/python.exe scripts/configure-local-enquiries.py
```

Apply the reviewed migrations in a backend terminal. This creates the existing
identity foundation and the independent enquiry tables:

```powershell
Set-Location C:\Projects\SSCA\backend
& ./.venv/Scripts/python.exe -m alembic upgrade head
& ./.venv/Scripts/python.exe -m alembic check
```

Run the API in that terminal. It listens only on the local machine, and forwarded
headers are not trusted:

```powershell
& ./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

In another PowerShell terminal, build and run the public site:

```powershell
Set-Location C:\Projects\SSCA\frontend
npm run build
npm run start -- --hostname 127.0.0.1 --port 3100
```

Open `http://127.0.0.1:3100/admissions`. The local preview accepts synthetic test
details. A saved submission shows a reference; a backend failure shows an error
and preserves the current form for retry. Restart both servers after changing
environment variables. Keep the two gateway keys aligned. If port 8000 changes,
update `BACKEND_URL` in `frontend/.env.local` locally.

## Staff follow-up

The authenticated portal at `/staff/login` is now implemented. Use
[the authentication setup and operations guide](authentication-and-staff-portal.md)
to create actual staff accounts with hidden local passphrase prompts. Routine
staff can search, view and update enquiries without server/database credentials.
Admin and explicitly authorised coaches are checked by FastAPI on every request.

### Legacy local maintenance tool

The original local command-line tool remains for trusted maintenance. Access is controlled by operating-system and local
database permissions; the `--actor` label records the operator's stated name,
not a verified authenticated user identity. Do not expose this tool over HTTP
or give untrusted staff server/database credentials as a substitute for RBAC.

In PowerShell at `C:\Projects\SSCA\backend`:

```powershell
& ./.venv/Scripts/python.exe -m app.enquiries list --status new --limit 25
$enquiryReference = Read-Host 'Paste an enquiry reference from the local list'
& ./.venv/Scripts/python.exe -m app.enquiries show $enquiryReference
& ./.venv/Scripts/python.exe -m app.enquiries update $enquiryReference --status contacted --actor 'Local operator' --note 'Follow-up recorded locally'
& ./.venv/Scripts/python.exe -m app.enquiries prune-rate-counters
```

`list` omits contact details. `show` displays contact details and history locally.
Use `update` after the corresponding real action, with a meaningful actor and
note. Statuses are `new`, `contacted`, `trial_scheduled`, `trial_completed` and
`closed`. An additional update can record another follow-up note or reopen an
enquiry. All changes append history; previous events are preserved.

Trial dates or arrangements can be noted after staff confirm them. No admission
approval, automated acceptance, slot reservation or player registration is
inferred from these statuses. Final approval rules remain an academy decision.

## Verification commands

In the backend directory, isolated tests do not modify MySQL:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& ./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
& ./.venv/Scripts/python.exe -m ruff check app tests alembic/versions
```

In the frontend directory, `npm run lint` and `npm run build` must pass. The
restricted execution sandbox blocks Tailwind's loopback worker; use normal local
PowerShell or the approved outside-sandbox execution path for the build.

With both servers running, in PowerShell at the project root:

```powershell
& backend/.venv/Scripts/python.exe scripts/check-public-workflow.py
```

This checks public routes, metadata, HTTP 404s, gateway failures, concurrent
duplicate submissions, persistence, rate limiting and follow-up history against
the real local MySQL database. It uses a unique synthetic email and removes only
its own synthetic enquiries and events on exit. It leaves short-lived rate
counters to expire normally. No external messages are sent.

## Before a real public launch

- Obtain approved academy content, photos, branding and verified contact details.
- Approve the enquiry privacy notice, retention period, deletion/request process
  and the person responsible for monitoring enquiries.
- Issue individual staff portal accounts and restrict local operator/database
  credentials to trusted maintainers before granting routine access to personal data.
- Configure a real public origin, HTTPS, restricted backend networking, request
  timeouts, perimeter rate limiting, backups and operational monitoring.
- Complete desktop/mobile visual and accessibility review in a working browser.
- Review and then remove the preview notice, noindex metadata and restrictive
  robots policy only when the website is approved for public indexing.

## Documentation checked

- [FastAPI request body validation](https://fastapi.tiangolo.com/tutorial/body-fields/)
- [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- Installed Next.js 16.5.3 documentation for pages, metadata and Route Handlers.
- [Motion reduced-motion support](https://motion.dev/docs/react-use-reduced-motion)
- [shadcn/ui manual setup](https://ui.shadcn.com/docs/installation/manual)
- [Starlette TestClient and its current HTTPX2 requirement](https://www.starlette.io/testclient/)
