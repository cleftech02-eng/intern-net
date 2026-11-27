"""Email invitations: issue, verify, accept and revoke.

Tokens are random, stored only as SHA-256 hashes, expire, and are single-use.
Status is tracked as ``pending``, ``accepted``, ``expired`` or ``revoked``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import APIError, Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import hash_password, new_opaque_token
from app.email_codes import hash_token, send_invitation_email
from app.models import Invitation, User
from app.rules import as_utc

ROLES = ("candidate", "admin")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _expired(invitation: Invitation) -> bool:
    return as_utc(invitation.expires_at) <= _now()


def issue(db: Session, inviter: User, email: str, role: str) -> tuple[Invitation, str, bool]:
    """Create a pending invitation and email its single-use link."""
    email = email.strip().lower()
    if role not in ROLES:
        raise ValidationFailed("Choose a valid role for the invitation.")
    if role == "admin" and not inviter.is_admin:
        raise Forbidden("Only an administrator can invite another administrator.")

    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with that email already exists.")

    pending = db.scalar(
        select(Invitation).where(Invitation.email == email, Invitation.status == "pending")
    )
    if pending is not None:
        if _expired(pending):
            pending.status = "expired"
            db.flush()
        else:
            raise Conflict("There is already a pending invitation for that email address.")

    raw = new_opaque_token()
    invitation = Invitation(
        email=email,
        role=role,
        token_hash=hash_token(raw),
        invited_by=inviter.id,
        expires_at=_now() + timedelta(hours=settings.invitation_hours),
    )
    db.add(invitation)
    db.flush()

    url = f"{settings.frontend_url.rstrip('/')}/invite?token={quote(raw)}"
    delivered = send_invitation_email(
        email, inviter.full_name, url, settings.invitation_hours
    )
    return invitation, url, delivered


def lookup(db: Session, raw_token: str) -> Invitation:
    """Return a usable invitation or raise 410 with a precise reason."""
    invitation = db.scalar(select(Invitation).where(Invitation.token_hash == hash_token(raw_token)))
    if invitation is None:
        raise APIError(410, "invitation_invalid", "This invitation link is not valid.")
    if invitation.status == "accepted":
        raise APIError(410, "invitation_used", "This invitation has already been accepted.")
    if invitation.status == "revoked":
        raise APIError(410, "invitation_revoked", "This invitation was revoked.")
    if invitation.status == "expired" or _expired(invitation):
        if invitation.status == "pending":
            invitation.status = "expired"
            db.commit()  # persist before raising, the request session rolls back
        raise APIError(410, "invitation_expired", "This invitation has expired. Ask for a new one.")
    return invitation


def accept(db: Session, raw_token: str, full_name: str, password: str) -> User:
    """Validate the token, create a verified account and consume the invitation."""
    invitation = lookup(db, raw_token)
    if db.scalar(select(User).where(User.email == invitation.email)):
        raise Conflict("An account with that email already exists.")

    user = User(
        full_name=full_name.strip(),
        email=invitation.email,
        password_hash=hash_password(password),
        role=invitation.role,
        email_verified=True,
        onboarding_completed=False,
    )
    db.add(user)
    invitation.status = "accepted"
    invitation.accepted_at = _now()
    db.flush()
    return user


def revoke(db: Session, inviter: User, invitation_id: str) -> Invitation:
    invitation = db.get(Invitation, invitation_id)
    if invitation is None:
        raise NotFound("Invitation")
    if invitation.invited_by != inviter.id and not inviter.is_admin:
        raise Forbidden("You can only revoke invitations you sent.")
    if invitation.status != "pending":
        raise Conflict("Only a pending invitation can be revoked.")
    invitation.status = "revoked"
    db.flush()
    return invitation


def sent_by(db: Session, inviter: User) -> list[Invitation]:
    return list(
        db.scalars(
            select(Invitation)
            .where(Invitation.invited_by == inviter.id)
            .order_by(Invitation.created_at.desc())
        ).all()
    )


def serialize(invitation: Invitation) -> dict:
    return {
        "id": invitation.id,
        "email": invitation.email,
        "role": invitation.role,
        "status": invitation.status,
        "expires_at": invitation.expires_at,
        "accepted_at": invitation.accepted_at,
        "created_at": invitation.created_at,
    }
