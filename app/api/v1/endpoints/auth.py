"""Authentication endpoints.

Two verification workflows share this module:

* registration: an emailed 6-digit OTP activates the account;
* login: email and password open a session directly, with no emailed code.

Invitations (phase 3) and the persisted lockout helper (phase 4) are here too.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import enforce
from app.database.connection import get_db
from app.schemas.auth import (
    InvitationAcceptIn,
    InvitationIn,
    LoginIn,
    PasswordResetConfirmIn,
    PasswordResetRequestIn,
    RefreshIn,
    RegisterIn,
    TokenPair,
    VerifyOtpIn,
)
from app.schemas.common import MessageResponse
from app.schemas.internship import GoogleIn
from app.schemas.user import UserOut
from app.services import auth_service, invitations
from app.services.notification_service import notify
from app.models import User

router = APIRouter(prefix="/auth", tags=["authentication"])


def _client_key(request: Request, suffix: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{suffix}:{host}"


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_days * 24 * 3600,
        path="/",
    )


# --------------------------------------------------------------------------- #
# Registration: account + emailed OTP
# --------------------------------------------------------------------------- #


@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict:
    enforce(_client_key(request, "register"))
    user, development_code = auth_service.register(
        db, full_name=payload.full_name, email=payload.email, password=payload.password
    )
    notify(
        db,
        user.id,
        title="Welcome to Intern-Net",
        message="Confirm your email with the 6-digit code we sent, then choose how you want to work.",
        type="account",
        link="/onboarding",
    )
    return {
        "user": UserOut.model_validate(user),
        "message": "We emailed a 6-digit code to confirm your account.",
        "requires_verification": True,
        # Development fallback only: issue_and_send returns None in production.
        "development_code": development_code,
    }


@router.post("/verify-otp")
def verify_otp(
    payload: VerifyOtpIn, response: Response, db: Session = Depends(get_db)
) -> dict:
    """A correct, unexpired OTP verifies the email and signs the user in."""
    user = auth_service.verify_otp(db, payload.email, payload.code)
    tokens = auth_service.issue_tokens(user)
    _set_session_cookie(response, tokens["access_token"])
    return {"message": "Email verified", "user": UserOut.model_validate(user), "tokens": tokens}


# --------------------------------------------------------------------------- #
# Login: email + password
# --------------------------------------------------------------------------- #


@router.post("/login")
def login(
    payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> dict:
    """Email and password open a session; only sign-up asks for a code."""
    enforce(_client_key(request, "login"))
    user = auth_service.authenticate(db, email=payload.email, password=payload.password)
    tokens = auth_service.issue_tokens(user)
    _set_session_cookie(response, tokens["access_token"])
    return {"message": "Signed in", "user": UserOut.model_validate(user), "tokens": tokens}


# --------------------------------------------------------------------------- #
# Google sign-in / sign-up
# --------------------------------------------------------------------------- #


@router.get("/google/config")
def google_config() -> dict:
    """Public client ID so the browser can render Google's button."""
    return {
        "enabled": settings.google_enabled,
        "client_id": settings.google_client_id if settings.google_enabled else "",
    }


@router.post("/google/session")
def google_session(
    payload: GoogleIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> dict:
    """Verify Google's ID token and open a session (creates the account if new)."""
    enforce(_client_key(request, "google"))
    user = auth_service.google_authenticate(db, payload.id_token)
    tokens = auth_service.issue_tokens(user)
    _set_session_cookie(response, tokens["access_token"])
    return {
        "message": "Signed in with Google",
        "user": UserOut.model_validate(user),
        "tokens": tokens,
    }


# --------------------------------------------------------------------------- #
# Invitations
# --------------------------------------------------------------------------- #


@router.post("/invitations", status_code=201)
def create_invitation(
    payload: InvitationIn,
    request: Request,
    db: Session = Depends(get_db),
    inviter: User = Depends(get_current_user),
) -> dict:
    """Any signed-in member can invite a candidate; only admins invite admins."""
    enforce(_client_key(request, "invitations"))
    invitation, url, delivered = invitations.issue(db, inviter, payload.email, payload.role)
    body = {
        "message": f"Invitation sent to {invitation.email}.",
        "invitation": invitations.serialize(invitation),
    }
    if settings.environment != "production" and not delivered:
        body["development_invite_url"] = url
    return body


@router.get("/invitations")
def list_invitations(
    db: Session = Depends(get_db), inviter: User = Depends(get_current_user)
) -> list[dict]:
    return [invitations.serialize(item) for item in invitations.sent_by(db, inviter)]


@router.get("/invitations/verify")
def verify_invitation(
    token: str = Query(min_length=10), db: Session = Depends(get_db)
) -> dict:
    """Public check used by the accept-invitation screen."""
    invitation = invitations.lookup(db, token)
    invited_by = db.get(User, invitation.invited_by) if invitation.invited_by else None
    return {
        "email": invitation.email,
        "role": invitation.role,
        "status": invitation.status,
        "expires_at": invitation.expires_at,
        "inviter": invited_by.full_name if invited_by else None,
    }


@router.post("/invitations/accept")
def accept_invitation(
    payload: InvitationAcceptIn, response: Response, db: Session = Depends(get_db)
) -> dict:
    """Consume the invitation, create a verified account and sign in."""
    user = invitations.accept(db, payload.token, payload.full_name, payload.password)
    tokens = auth_service.issue_tokens(user)
    _set_session_cookie(response, tokens["access_token"])
    notify(
        db,
        user.id,
        title="Welcome to Intern-Net",
        message="Your invitation is accepted. Choose how you want to work.",
        type="account",
        link="/onboarding",
    )
    return {"message": "Invitation accepted", "user": UserOut.model_validate(user), "tokens": tokens}


@router.post("/invitations/{invitation_id}/revoke")
def revoke_invitation(
    invitation_id: str,
    db: Session = Depends(get_db),
    inviter: User = Depends(get_current_user),
) -> dict:
    invitation = invitations.revoke(db, inviter, invitation_id)
    return {"message": "Invitation revoked", "invitation": invitations.serialize(invitation)}


# --------------------------------------------------------------------------- #
# Session tokens and password recovery
# --------------------------------------------------------------------------- #


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshIn, db: Session = Depends(get_db)) -> TokenPair:
    return TokenPair(**auth_service.refresh(db, payload.refresh_token))


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response) -> MessageResponse:
    """Clear the login cookie; stored bearer tokens are discarded by the client."""
    response.delete_cookie(settings.session_cookie_name, path="/")
    return MessageResponse(message="Signed out. Remove the stored tokens on the client.")


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequestIn, db: Session = Depends(get_db)) -> dict:
    token = auth_service.request_password_reset(db, payload.email)
    return {
        "message": "If that email exists, a reset link has been sent.",
        "development_token": token if settings.environment != "production" else None,
    }


@router.post("/password-reset/confirm", response_model=MessageResponse)
def confirm_password_reset(
    payload: PasswordResetConfirmIn, db: Session = Depends(get_db)
) -> MessageResponse:
    auth_service.reset_password(db, payload.token, payload.new_password)
    return MessageResponse(message="Password updated. You can now sign in.")
