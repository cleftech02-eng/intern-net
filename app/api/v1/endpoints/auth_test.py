"""Development-only endpoints for trying Google sign-in and email delivery.

The browser client is not built yet, so nothing can produce a real Google ID
token or receive a code. These routes feed the same services the production
endpoints use, which means they exercise the real account rules:

* ``POST /auth/google/test-session`` - Google claims -> account + session
* ``POST /auth/google/test-signup``  - Google claims + invite code -> emailed code
* ``GET  /auth/email/config``        - which mail transport the server would use
* ``POST /auth/email/test``          - send a real code through that transport

Every route here answers 404 in production, or whenever ``TEST_ENDPOINTS=false``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import enforce
from app.core.session_cookie import set_session_cookie
from app.database.connection import get_db
from app.email_codes import issue_and_send
from app.schemas.auth import GoogleTestIn, GoogleTestSignupIn
from app.schemas.internship import EmailIn
from app.schemas.user import UserOut
from app.services import auth_service, internship_service

router = APIRouter(prefix="/auth", tags=["authentication (test)"])


def _client_key(request: Request, suffix: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{suffix}:{host}"


def _require_test_mode() -> None:
    if not settings.test_endpoints_enabled:
        raise HTTPException(status_code=404, detail="Not found")


def _claims(payload: GoogleTestIn) -> dict:
    """The claims a real Google token would carry for this address."""
    email = str(payload.email).strip().lower()
    return {
        "email": email,
        "email_verified": "true",
        "sub": payload.sub or f"test-{email}",
        "name": (payload.full_name or email.split("@")[0]).strip(),
    }


@router.get("/email/config")
def email_config() -> dict:
    """Which transport the server would use; contains no secrets."""
    _require_test_mode()
    return {
        "transport": settings.active_mail_transport,
        "delivery_available": settings.mail_configured,
        "from_address": settings.smtp_from or settings.mail_from,
        "environment": settings.environment,
        "test_endpoints_enabled": settings.test_endpoints_enabled,
    }


@router.post("/email/test")
def email_test(
    payload: EmailIn, request: Request, db: Session = Depends(get_db)
) -> dict:
    """Issue a real 6-digit code through the configured transport."""
    _require_test_mode()
    enforce(_client_key(request, "email-test"))
    code = issue_and_send(db, str(payload.email).strip().lower())
    transport = settings.active_mail_transport
    return {
        "message": (
            "A provider accepted the email."
            if code is None
            else "No provider accepted it; the code is returned instead."
        ),
        "transport": transport,
        "delivered": code is None,
        "development_code": code,
    }


@router.post("/google/test-session")
def google_test_session(
    payload: GoogleTestIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict:
    """Same flow as POST /auth/google/session, with claims instead of a token."""
    _require_test_mode()
    enforce(_client_key(request, "google-test"))
    user = auth_service.google_authenticate_with_claims(db, _claims(payload))
    tokens = auth_service.issue_tokens(user)
    set_session_cookie(response, tokens["access_token"])
    return {
        "message": "Signed in with Google (test claims)",
        "user": UserOut.model_validate(user),
        "tokens": tokens,
    }


@router.post("/google/test-signup", status_code=201)
def google_test_signup(
    payload: GoogleTestSignupIn, request: Request, db: Session = Depends(get_db)
) -> dict:
    """Same flow as POST /auth/google: invite code, then an emailed code."""
    _require_test_mode()
    enforce(_client_key(request, "google-test"))
    development_code = internship_service.google_sign_in_with_claims(
        db, _claims(payload), payload.track, payload.invite_code
    )
    return {
        "message": "Verification code sent",
        "email": str(payload.email).strip().lower(),
        "development_code": development_code,
    }
