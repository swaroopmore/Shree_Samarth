"""Local operator tool. Requires trusted OS access and the database credentials.

Never expose this module as an unauthenticated HTTP service.
"""

import argparse
import json
from uuid import UUID

from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.models.admissions import (
    AdmissionEnquiry,
    EnquiryEvent,
    EnquiryRateBucket,
    utc_now,
)

STATUSES = ("new", "contacted", "trial_scheduled", "trial_completed", "closed")


def update_status(db, reference: str, status: str, actor: str, note: str):
    enquiry = db.scalar(
        select(AdmissionEnquiry)
        .where(AdmissionEnquiry.reference == reference)
        .with_for_update()
    )
    if enquiry is None:
        raise ValueError("Enquiry not found")
    if (
        status not in STATUSES
        or not 2 <= len(actor.strip()) <= 100
        or not 3 <= len(note.strip()) <= 1000
    ):
        raise ValueError(
            "Use a valid status, operator name (2–100 characters) and note (3–1000 characters)"
        )
    db.add(
        EnquiryEvent(
            enquiry_reference=reference,
            actor=actor.strip(),
            previous_status=enquiry.status,
            status=status,
            note=note.strip(),
        )
    )
    enquiry.status = status
    enquiry.updated_at = utc_now()
    db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "prune-rate-counters",
        help="Remove expired, pseudonymous spam-prevention counters",
    )
    listing = commands.add_parser(
        "list", help="List references without contact information"
    )
    listing.add_argument("--status", choices=STATUSES)
    listing.add_argument("--limit", type=int, default=25)
    show = commands.add_parser(
        "show", help="Show contact details and follow-up history locally"
    )
    show.add_argument("reference", type=UUID)
    update = commands.add_parser("update", help="Record a follow-up or status change")
    update.add_argument("reference", type=UUID)
    update.add_argument("--status", choices=STATUSES, required=True)
    update.add_argument(
        "--actor", required=True, help="Name of the authorised local operator"
    )
    update.add_argument(
        "--note",
        required=True,
        help="Operational follow-up note; avoid unnecessary personal data",
    )
    args = parser.parse_args()
    with SessionLocal() as db:
        if args.command == "prune-rate-counters":
            result = db.execute(
                delete(EnquiryRateBucket).where(
                    EnquiryRateBucket.expires_at < utc_now()
                )
            )
            db.commit()
            print(f"Removed {result.rowcount} expired rate counters.")
        elif args.command == "list":
            if not 1 <= args.limit <= 100:
                parser.error("Limit must be between 1 and 100")
            query = (
                select(AdmissionEnquiry)
                .order_by(AdmissionEnquiry.created_at.desc())
                .limit(args.limit)
            )
            if args.status:
                query = query.where(AdmissionEnquiry.status == args.status)
            print(
                json.dumps(
                    [
                        {
                            "reference": item.reference,
                            "status": item.status,
                            "branch": item.preferred_branch,
                            "created_at_utc": item.created_at.isoformat(),
                        }
                        for item in db.scalars(query)
                    ],
                    indent=2,
                )
            )
        elif args.command == "show":
            item = db.get(AdmissionEnquiry, str(args.reference))
            if item is None:
                parser.exit(1, "Enquiry not found\n")
            events = db.scalars(
                select(EnquiryEvent)
                .where(EnquiryEvent.enquiry_reference == item.reference)
                .order_by(EnquiryEvent.id)
            )
            print(
                json.dumps(
                    {
                        "reference": item.reference,
                        "contact_name": item.contact_name,
                        "email": item.email,
                        "phone": item.phone,
                        "preferred_branch": item.preferred_branch,
                        "message": item.message,
                        "status": item.status,
                        "consent_version": item.consent_version,
                        "consent_at_utc": item.consent_at.isoformat(),
                        "history": [
                            {
                                "actor": event.actor,
                                "previous_status": event.previous_status,
                                "status": event.status,
                                "note": event.note,
                                "created_at_utc": event.created_at.isoformat(),
                            }
                            for event in events
                        ],
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
        else:
            try:
                update_status(
                    db, str(args.reference), args.status, args.actor, args.note
                )
            except ValueError as exc:
                parser.exit(1, f"{exc}\n")
            print("Follow-up saved. No player account was created.")


if __name__ == "__main__":
    main()
