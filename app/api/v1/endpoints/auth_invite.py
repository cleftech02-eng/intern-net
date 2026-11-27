"""Invite-only sign-up with an emailed 6-digit code (guide, page 17)."""
from __future__ import annotations
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.rate_limit import enforce
from app.database.connection import get_db
from app.email_codes import issue_and_send
from app.schemas.internship import CodeVerifyIn, EmailIn, GoogleIn, InviteSignupIn
from app.schemas.user import UserOut
from app.services import internship_service
from app.services.notification_service import notify

router = APIRouter(prefix="/auth", tags=["invite authentication"])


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


@router.post("/signup", status_code=201)
def signup(payload: InviteSignupIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """Details + invite code. Creates an unverified account and emails a code."""
    enforce(_client_key(request, "invite-signup"))
    user, development_code = internship_service.register(db, payload)
    notify(
        db,
        user.id,
        title="Welcome to Intern-Net",
        message="Confirm your email with the 6-digit code, then choose how you want to work.",
        type="account",
        link="/onboarding",
    )
    return {
        "message": "Verification code sent",
        "email": user.email,
        "track": internship_service.track_slug(user),
        # Local development only: there is no Brevo key, so the UI shows the code.
        "development_code": development_code,
    }


@router.post("/send-code")
def send_code(payload: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict:
    enforce(_client_key(request, "send-code"))
    development_code = issue_and_send(db, payload.email.strip().lower())
    return {"message": "Verification code sent", "development_code": development_code}


@router.post("/verify-code")
def verify_code(
    payload: CodeVerifyIn, response: Response, db: Session = Depends(get_db)
) -> dict:
    """Right code: the email is verified, a cycle starts and the cookie is set."""
    user = internship_service.verify_account(db, payload.email, payload.code)
    tokens = internship_service.issue_tokens(user)
    _set_session_cookie(response, tokens["access_token"])
    return {
        "message": "Email verified",
        "user": UserOut.model_validate(user),
        "tokens": tokens,
    }


@router.post("/google")
def google_sign_in(payload: GoogleIn, db: Session = Depends(get_db)) -> dict:
    """Google proves the email; our own emailed code is still required."""
    development_code = internship_service.google_sign_in(db, payload)
    return {"message": "Verification code sent", "development_code": development_code}
