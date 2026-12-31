# SSCA - Project Decisions

## Confirmed Decisions

- Frontend: Next.js with TypeScript.
- Backend: FastAPI.
- Database: MySQL 8.
- Architecture: Modular monolith.
- Authentication: JWT.
- Object storage: Amazon S3.
- AI provider: Google Gemini.
- Production hosting: AWS.
- Version control: Git and GitHub.

## Development Priorities

1. Public Website
2. Academy Management
3. Match Intelligence
4. Cricket Analysis
5. AI Intelligence
6. Live Cricket - Deferred

## Important Rules

- Staff authentication uses host-only HttpOnly access/refresh cookies through
  Next.js, plus same-origin and session-bound CSRF validation. No tokens in localStorage.
- Refresh tokens are opaque and hashed at rest. Rotation preserves absolute expiry;
  consumed-token reuse revokes the session. JWT permissions are rechecked in MySQL.
- Enquiry permissions are admin or explicitly delegated coach access; players are denied.
- Staff enquiry changes record the authenticated user ID and require the latest version.
- Real owner/staff passwords are chosen through local hidden prompts, not supplied in chat.

- Continue directly in the shared workspace under the user's latest authorisation;
  explain milestones instead of waiting for manual execution after every command.
- Public website enquiry data is separate from player registration and user accounts.
- Use a same-origin Next.js gateway with a server-only key for public enquiry writes.
  This key is not user authentication. No public enquiry reads are exposed.
- Provide a local operator follow-up tool until authenticated staff workflows are
  implemented. Its actor field is an operational label, not a verified identity.
- Do not invent final admission approval rules, send unconfigured notifications,
  or promise a trial from an enquiry receipt.

- Preserve original match PDFs.
- AI reports require coach approval.
- Backend enforces all permissions.
- Never commit secrets.
