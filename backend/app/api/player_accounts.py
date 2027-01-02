from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.academy import admin
from app.api.auth import current_staff, require_staff_gateway
from app.core.database import get_db
from app.models.academy import Player
from app.schemas.player_portal import AccountAction, InviteInput
from app.services.academy import locked
from app.services.player_accounts import account_action, account_info, invite

router = APIRouter(
    prefix="/api/v1/staff/academy/players",
    tags=["Player account provisioning"],
    dependencies=[Depends(require_staff_gateway)],
)
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[tuple, Depends(admin)]


def admin_reader(staff: Annotated[tuple, Depends(current_staff)]):
    if "admin" not in {role.name for role in staff[0].roles}:
        raise HTTPException(
            403, "Only academy admins can manage player login accounts."
        )
    return staff


@router.get("/{identity}/account")
def account(identity: int, db: DB, staff: Annotated[tuple, Depends(admin_reader)]):
    return account_info(db, locked(db, Player, identity))


@router.post("/{identity}/account/invitation")
def issue_invitation(identity: int, payload: InviteInput, db: DB, staff: Admin):
    return invite(db, identity, payload, staff[0])


@router.post("/{identity}/account/action")
def manage_account(identity: int, payload: AccountAction, db: DB, staff: Admin):
    return account_action(db, identity, payload, staff[0])
