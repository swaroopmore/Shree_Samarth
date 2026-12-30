# Development audit and continuation plan

## Existing work

The repository is a modular-monolith foundation with separate Next.js and FastAPI
applications. The database configuration and ORM relationships exist, but there
are no migration revisions, authentication routes, application services or
business request/response schemas. Three infrastructure endpoints exist; only
the welcome and application health endpoints have tests.

The initial frontend was the default Next.js page. Infrastructure and scripts
are scaffolding, not evidence of deployed services. Documentation previously
underreported setup progress, and no complete endpoint inventory exists from
which to calculate a reliable completion percentage.

## Dependencies and boundaries

- Public website: approved academy content and an admission enquiry workflow.
- Authentication: users, roles, revocable sessions and audit history.
- Academy management: branches, programmes, batches and player profiles; then
  attendance and monthly fees with change history and backend permissions.
- Match intelligence: secure immutable source files, extraction, verification
  and matching to registered players.
- Analytics: verified match records and deterministic Python calculations.
- AI: validated analytics, provider abstraction, review and versioned publication.

Implement these capabilities as modules when needed rather than creating empty
folders for every future feature. Public enquiries must remain separate from
registered player accounts. Private data access belongs in FastAPI permissions.

## Immediate implementation

An initial public website draft now uses reusable site components and a typed
content catalogue. All ten supporting public routes are statically generated.
The confirmed academy identity and two branch names are the only factual academy
details used. Other information is explicitly awaiting approval.

The existing frontend dependencies are retained. No external fonts or photos are
downloaded. shadcn/ui and Motion remain planned dependencies rather than being
claimed as installed. The draft uses native accessible navigation and CSS.

## Remaining decisions and limitations

Verification: the production build, ESLint and standalone TypeScript check passed.
Both existing backend tests passed outside the restricted sandbox. The installed
Starlette TestClient emits a deprecation warning about its httpx integration;
dependency migration remains pending. Production builds also require local
worker connections, which are blocked inside the restricted sandbox.
All eleven public pages passed local production HTTP checks. Unknown dynamic
URLs currently use the streamed not-found path and respond with HTTP 200;
correct status handling remains an open routing issue. Desktop/mobile visual
review has not yet been performed.

- Actual academy assets, contacts, schedules, programme details and admission
  approval rules require academy input before public launch.
- Online enquiry submission needs persistence, validation, abuse controls,
  privacy information and an authorised staff follow-up interface.
- Authentication storage must be explained before implementation as required
  by the master prompt.
- Database health currently responds with HTTP 200 even on failure.
- Dependency lockfiles exist; no dependency upgrades were performed in this milestone.
- Production hosting, backups, notifications and AI integrations are not configured.
