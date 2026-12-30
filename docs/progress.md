# SSCA development progress

## Working agreement

The original requirements are preserved in `master-development-prompt.md`.
The user has authorised direct implementation and verification by the coding agent,
replacing the original requirement to wait for manual execution at every step.
Retain the confirmed stack, feature priority and academy content restrictions.

## Baseline audit

- [x] Next.js, TypeScript and Tailwind application scaffold.
- [x] FastAPI application and three GET endpoints: `/`, `/health`, `/health/database`.
- [x] Environment-based configuration and SQLAlchemy MySQL engine/session setup.
- [x] Alembic environment configured.
- [x] User, Role and many-to-many association models written.
- [x] Two endpoint tests written.
- [ ] Verify MySQL availability and actual schema.
- [ ] Create and verify migration revisions.
- [x] Existing backend tests pass: 2 passed; sandbox restrictions required an outside-sandbox run.
- [ ] Fix database health endpoint to return a failure HTTP status on connection failure.

No authentication or business APIs existed at the baseline. A model does not count as an implemented API.
Existing uncommitted model and environment-example changes belong to the user and are preserved.

## Current milestone: public website draft

- [x] Replace starter homepage with academy identity and required section order.
- [x] Shared desktop/mobile navigation and footer.
- [x] Home, About, Coaches, Programmes, Facilities, Locations, Achievements,
      Gallery, Matches, Admissions and Contact routes.
- [x] Shared content catalogue for easy replacement of provisional information.
- [x] Combined locations experience for the two confirmed branches.
- [x] Enquiry → trial → registration journey explained.
- [x] Explicitly labelled photograph and content placeholders.
- [x] Page metadata, skip link, keyboard focus styles and reduced-motion support.
- [x] Preview pages request no search indexing until approved for publication.
- [x] Production build, ESLint and standalone TypeScript check pass.
- [x] All eleven public pages return HTTP 200 and include the main content landmark.
- [ ] Resolve unknown dynamic URLs returning streamed HTTP 200 instead of HTTP 404.
- [ ] Visually verify desktop and mobile layouts.
- [ ] Add working enquiry persistence, validation and staff follow-up workflow.
- [ ] Add shadcn/ui and Motion when interactive features require them.
- [ ] Replace provisional branding and content with approved academy assets.

The website is a draft, not a completed production deliverable. No enquiry form
pretends to submit data. No contact information, coach details, facilities,
achievements, schedules or fees have been invented.

## Subsequent milestones

1. Finish public website verification and enquiry workflow.
2. Authentication and user management, including a documented browser token-storage design.
3. Academy management.
4. Match intelligence and permanent source archive.
5. Deterministic cricket analytics.
6. Gemini intelligence with coach approval and report versions.
7. Notifications, quality assurance and AWS deployment.

Live cricket remains deferred. No production deployment or paid integration is configured.
