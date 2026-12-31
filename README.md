# Shri Samarth Cricket Academy (SSCA)

A complete digital platform for cricket academy management,
match intelligence, cricket analytics and AI-powered reporting.

## Technology Stack

- Frontend: Next.js, TypeScript, Tailwind CSS
- Backend: Python, FastAPI
- Database: MySQL 8
- ORM: SQLAlchemy 2
- Migrations: Alembic
- Background Jobs: Celery and Redis
- File Storage: Amazon S3
- AI: Google Gemini

## Project Structure

- frontend/       Next.js application
- backend/        FastAPI application
- docs/           Project documentation
- infrastructure/ Deployment and infrastructure
- scripts/        Development scripts

## Development Status

Public website and admission enquiry functionality are implemented for local
preview. Academy content and public-launch approvals remain pending.

See [development progress](docs/progress.md), the
[admission enquiry runbook](docs/admissions-runbook.md), and the
[original master requirements](docs/master-development-prompt.md).

The admission flow saves enquiries independently of player registration, returns
a reference, and supports local staff follow-up with history. No public enquiry
list is exposed and no external notifications are sent.

Staff authentication and enquiry management are available at `/staff/login`.
See [secure token storage and staff account setup](docs/authentication-and-staff-portal.md).
Actual staff accounts use locally chosen passphrases; there is no public signup
or default admin password.
