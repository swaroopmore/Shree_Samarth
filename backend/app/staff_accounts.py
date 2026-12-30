"""Trusted local account administration. Passwords are entered with hidden prompts."""

import argparse
import getpass
import re

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import password_hasher
from app.models import Role, StaffSession, User
from app.models.admissions import utc_now
from app.services.auth import audit


def set_password(user: User, password: str):
    if not 15 <= len(password) <= 128:
        raise ValueError("Use a unique passphrase containing 15–128 characters.")
    user.password_hash = password_hasher.hash(password)


def create_staff(db, username: str, password: str, role: str, enquiries: bool = False):
    username = username.lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,50}", username) or role not in (
        "admin",
        "coach",
    ):
        raise ValueError(
            "Use a 3–50 character username (letters, digits, . _ -) and an admin or coach role."
        )
    if db.scalar(select(User.id).where(User.username == username)):
        raise ValueError(
            "That username already exists; existing accounts were not modified."
        )
    user = User(username=username, is_active=True, can_manage_enquiries=enquiries)
    set_password(user, password)
    role_record = db.scalar(select(Role).where(Role.name == role))
    if not role_record:
        role_record = Role(name=role)
        db.add(role_record)
    user.roles.append(role_record)
    db.add(user)
    db.flush()
    audit(db, user.id, None, "local_account_created")
    db.commit()
    return user


def revoke_user_sessions(db, user: User, action="local_sessions_revoked"):
    rows = db.scalars(
        select(StaffSession)
        .where(StaffSession.user_id == user.id, StaffSession.revoked_at.is_(None))
        .with_for_update()
    )
    for row in rows:
        row.revoked_at = utc_now()
    audit(db, user.id, None, action)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--username", required=True)
    create.add_argument("--role", choices=("admin", "coach"), required=True)
    create.add_argument(
        "--enquiries", action="store_true", help="Explicit enquiry access for a coach"
    )
    for name in ("reset-password", "deactivate", "activate", "revoke-sessions"):
        command = sub.add_parser(name)
        command.add_argument("--username", required=True)
    permissions = sub.add_parser("enquiry-access")
    permissions.add_argument("--username", required=True)
    permissions.add_argument("--allow", choices=("yes", "no"), required=True)
    args = parser.parse_args()
    with SessionLocal() as db:
        try:
            if args.command in ("create", "reset-password"):
                password = getpass.getpass(
                    "New passphrase (15–128 characters; hidden): "
                )
                if password != getpass.getpass("Repeat passphrase: "):
                    raise ValueError("Passphrases did not match.")
            if args.command == "create":
                create_staff(db, args.username, password, args.role, args.enquiries)
            else:
                user = db.scalar(
                    select(User)
                    .where(User.username == args.username.lower())
                    .with_for_update()
                )
                if not user:
                    raise ValueError("Account not found.")
                if args.command == "reset-password":
                    set_password(user, password)
                elif args.command in ("activate", "deactivate"):
                    user.is_active = args.command == "activate"
                elif args.command == "enquiry-access":
                    user.can_manage_enquiries = args.allow == "yes"
                revoke_user_sessions(
                    db, user, f"local_{args.command.replace('-', '_')}"
                )
                db.commit()
        except ValueError as exc:
            parser.exit(1, f"{exc}\n")
    print(
        "Account operation completed. Existing sessions were revoked where applicable. No password was printed."
    )


if __name__ == "__main__":
    main()
