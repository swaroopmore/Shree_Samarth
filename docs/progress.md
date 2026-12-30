# SSCA development progress

## Working agreement

The [master requirements](master-development-prompt.md) remain the project scope.
The latest user instruction authorises direct implementation and verification.
Keep the confirmed stack, module order and academy content restrictions.

## Completed foundation

- [x] Next.js / TypeScript / Tailwind frontend and FastAPI backend.
- [x] Environment-based MySQL configuration and SQLAlchemy sessions.
- [x] Verified local MySQL availability; the database was empty before migration.
- [x] User, Role and association models preserved; only import order was tidied.
- [x] Applied Alembic revisions 0001 (identity) and 0002 (enquiries).
- [x] Alembic schema consistency check: no outstanding changes.
- [x] Database health returns 503 when disconnected.
- [x] SQL parameter logging disabled for contact-data protection.

## Current milestone: public website and local enquiry workflow

- [x] All eleven required public pages, shared header/footer and mobile navigation.
- [x] Required homepage section order and provisional green/gold/ivory visual design.
- [x] Typed content catalogue; explicit unknown-content/photo placeholders.
- [x] Both branches in a combined locations experience.
- [x] Page titles/descriptions, skip link, focus styles and reduced-motion support.
- [x] Explicit routes; unknown and nested URLs return HTTP 404.
- [x] Preview noindex metadata and restrictive robots policy.
- [x] Admission form with adult contact consent and an enquiry privacy notice.
- [x] Real Next.js → FastAPI → MySQL persistence and saved-reference receipt.
- [x] Bounded requests, validation, honeypot and persistent submission limits.
- [x] Duplicate-safe retries, including simultaneous requests against MySQL.
- [x] No public enquiry reads, no automatic accounts or registration.
- [x] Local operator listing, contact-detail lookup and follow-up history.
- [x] Local setup script creates server-only secrets in ignored files.
- [x] Locally owned shadcn/ui-style Radix button and pinned Motion dependency.
- [x] Production build, frontend lint and backend lint pass.
- [x] Isolated backend tests and full synthetic MySQL workflow pass.
- [x] 19 backend tests pass without warnings; dependency consistency check passes.
- [x] Synthetic integration enquiry records removed after verification.
- [x] [Runbook](admissions-runbook.md) documents setup, operation and tests.
- [ ] Desktop/mobile browser visual and interaction review: browser attachment failed
      and the subsequent UI tool call was aborted; no visual pass is claimed.
- [ ] Academy-approved real content, photographs, branding and contact details.
- [ ] Approved privacy/retention process and assigned enquiry follow-up owner.

The local functionality is implemented and HTTP-tested. It is not a public
production launch. Staff follow-up currently uses a trusted local operator tool;
an authenticated portal belongs to the next milestone. No external notifications
are sent, and no final admission approval rule is assumed.

## Next milestones

1. Complete browser review and academy content/launch prerequisites.
2. Authentication and staff portal: explain browser token storage first, then
   implement JWT sessions, revocation, RBAC and verified operator identity.
3. Academy management.
4. Match intelligence, deterministic analytics and reviewed AI reports.
5. Notifications, security/quality work and AWS deployment.

Live cricket remains deferred. No production deployment or paid integration was performed.
