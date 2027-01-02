import secrets
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import digest, password_hasher, same_digest
from app.models import PlayerInvitation, Role, StaffSession, User
from app.models.academy import Player
from app.models.admissions import utc_now
from app.services.academy import event, locked, version
from app.services.auth import audit, throttle_login


def exclusive_player(user):
    return {role.name for role in user.roles} == {"player"}


def revoke(db, user_id):
    for session in db.scalars(
        select(StaffSession)
        .where(StaffSession.user_id == user_id, StaffSession.revoked_at.is_(None))
        .with_for_update()
    ):
        session.revoked_at = utc_now()


def revoke_invitations(db, player_id):
    for invitation in db.scalars(
        select(PlayerInvitation)
        .where(
            PlayerInvitation.player_id == player_id,
            PlayerInvitation.used_at.is_(None),
            PlayerInvitation.revoked_at.is_(None),
        )
        .with_for_update()
    ):
        invitation.revoked_at = utc_now()


def account_info(db, player):
    user = db.get(User, player.user_id) if player.user_id else None
    invitation = db.scalar(
        select(PlayerInvitation)
        .where(
            PlayerInvitation.player_id == player.id,
            PlayerInvitation.used_at.is_(None),
            PlayerInvitation.revoked_at.is_(None),
            PlayerInvitation.expires_at > utc_now(),
        )
        .order_by(PlayerInvitation.created_at.desc())
        .limit(1)
    )
    return {
        "player_code": player.player_code,
        "version": player.version,
        "username": user.username if user else None,
        "account_active": bool(user and user.is_active),
        "profile_active": player.status == "active",
        "invitation_expires_at": invitation.expires_at.isoformat()
        if invitation
        else None,
    }


def invite(db, identity, payload, actor):
    player = locked(db, Player, identity)
    version(player, payload.version)
    if player.status != "active":
        raise HTTPException(
            422, "Activate the registered player profile before issuing access."
        )
    user = locked(db, User, player.user_id) if player.user_id else None
    if user and not exclusive_player(user):
        raise HTTPException(
            409,
            "The linked account requires administrator review. Staff accounts cannot be provisioned as player accounts.",
        )
    if not user:
        username = player.player_code.lower()
        if db.scalar(select(User.id).where(User.username == username)):
            raise HTTPException(
                409,
                "That player username already exists. Existing accounts were not linked or modified.",
            )
        role = db.scalar(select(Role).where(Role.name == "player"))
        if not role:
            role = Role(name="player")
            db.add(role)
        user = User(
            username=username,
            is_active=False,
            password_hash=password_hasher.hash(secrets.token_urlsafe(48)),
            roles=[role],
        )
        db.add(user)
        db.flush()
        player.user_id = user.id
    user.is_active = False
    revoke(db, user.id)
    revoke_invitations(db, player.id)
    token = f"{uuid4()}.{secrets.token_urlsafe(48)}"
    invitation = PlayerInvitation(
        id=token.split(".", 1)[0],
        player_id=player.id,
        user_id=user.id,
        secret_hash=digest(token),
        issued_by=actor.id,
        expires_at=utc_now() + timedelta(hours=24),
    )
    db.add(invitation)
    player.version += 1
    event(
        db,
        actor,
        "player",
        player.id,
        "player_access_invited",
        {"username": user.username, "expires_at": invitation.expires_at.isoformat()},
    )
    audit(db, user.id, None, "player_invitation_issued")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "The account changed. Reload before issuing another link."
        ) from None
    return {**account_info(db, player), "activation_token": token}


def activate(db, payload):
    # A token is a bearer secret. It is never logged, stored raw, or echoed back.
    token = payload.token
    throttle_login(db, f"player-activation:{token.split('.', 1)[0]}")
    try:
        invitation_id = str(UUID(token.split(".", 1)[0]))
    except ValueError:
        raise HTTPException(
            400, "This activation link is invalid, expired or already used."
        ) from None
    found = db.get(PlayerInvitation, invitation_id)
    if not found:
        raise HTTPException(
            400, "This activation link is invalid, expired or already used."
        )
    # Match the admin writer's player -> user -> invitation lock order.
    player = locked(db, Player, found.player_id)
    user = locked(db, User, found.user_id)
    invitation = db.scalar(
        select(PlayerInvitation)
        .where(PlayerInvitation.id == invitation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        invitation.used_at
        or invitation.revoked_at
        or invitation.expires_at <= utc_now()
        or not same_digest(token, invitation.secret_hash)
        or player.user_id != user.id
        or player.status != "active"
        or not exclusive_player(user)
    ):
        raise HTTPException(
            400, "This activation link is invalid, expired or already used."
        )
    user.password_hash = password_hasher.hash(payload.password.get_secret_value())
    user.is_active = True
    invitation.used_at = utc_now()
    revoke(db, user.id)
    audit(db, user.id, None, "player_account_activated")
    db.commit()
    return {
        "message": "Passphrase set. Sign in to the player portal.",
        "username": user.username,
    }


def account_action(db, identity, payload, actor):
    player = locked(db, Player, identity)
    version(player, payload.version)
    if not player.user_id:
        raise HTTPException(404, "No player login has been provisioned.")
    user = locked(db, User, player.user_id)
    if not exclusive_player(user):
        raise HTTPException(409, "The linked account requires administrator review.")
    revoke(db, user.id)
    if payload.action == "deactivate":
        user.is_active = False
        revoke_invitations(db, player.id)
    player.version += 1
    event(
        db,
        actor,
        "player",
        player.id,
        f"player_access_{payload.action}",
        {"username": user.username},
    )
    audit(db, user.id, None, f"player_access_{payload.action}")
    db.commit()
    return account_info(db, player)
