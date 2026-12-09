"""Registration, password login, Google sign-in and OTP verification.

This is the single authentication service for the workplace app. Only
registration uses the 6-digit code machinery (``app.email_codes``); login is
email + password, or Google, and sets a session immediately.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import account_lock
from app.core.config import settings
from app.core.exceptions import Conflict, Forbidden, NotFound, Unauthorized, ValidationFailed
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_opaque_token,
    verify_password,
)
from app.email_codes import issue_and_send, require_valid_code
from app.google_auth import google_subject, verify_google_token
from app.models import User
from app.rules import as_utc


def _now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def issue_tokens(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


def register(db: Session, *, full_name: str, email: str, password: str) -> tuple[User, str | None]:
    """Create an unverified account and email a single-use 6-digit OTP."""
    email = normalize_email(email)
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with that email already exists.")

    user = User(
        full_name=full_name.strip(),
        email=email,
        password_hash=hash_password(password),
        email_verified=False,
    )
    db.add(user)
    db.flush()

    development_code = issue_and_send(db, email)
    return user, development_code


def google_authenticate(db: Session, id_token: str) -> User:
    """Sign in or sign up with a Google ID token."""
    return google_authenticate_with_claims(db, verify_google_token(id_token))


def find_google_account(db: Session, email: str, claims: dict) -> User | None:
    """Find the account these claims belong to, and refuse identity clashes.

    Two rules keep one Google identity on one account:

    * a Google subject that is already linked to another account is rejected;
    * an account already linked to a different subject is rejected.
    """
    sub = google_subject(claims)
    user = db.scalar(select(User).where(User.email == email))
    if not sub:
        return user

    linked = db.scalar(select(User).where(User.google_id == sub))
    if linked is not None and (user is None or linked.id != user.id):
        raise Conflict("This Google account is already linked to another Intern-Net account.")
    if user is not None and user.google_id and user.google_id != sub:
        raise Conflict("This email is already linked to a different Google account.")
    return user


def google_authenticate_with_claims(db: Session, claims: dict) -> User:
    """Sign in or sign up from Google claims that were already verified.

    Google has already verified the address, so the account is activated
    immediately and no second emailed code is required. Existing password
    accounts are linked to the Google subject on first use.

    The test endpoint feeds synthetic claims in here, so this must stay the
    single implementation of the Google account rules.
    """
    email = normalize_email(str(claims["email"]))
    user = find_google_account(db, email, claims)

    if user is None:
        try:
            user = User(
                full_name=str(claims.get("name") or email.split("@")[0]).strip(),
                email=email,
                password_hash="",
                email_verified=True,
                role="candidate",
                google_id=google_subject(claims),
            )
            db.add(user)
            db.flush()
        except IntegrityError as exc:
            # Two requests raced on the same address or subject. The unique
            # email/google_id index settles it; report it as a normal conflict.
            db.rollback()
            raise Conflict(
                "This Google account is already linked to another Intern-Net account."
            ) from exc
    else:
        if not user.email_verified:
            user.email_verified = True
        if not user.google_id:
            user.google_id = google_subject(claims)

    account_lock.clear_failures(db, email)
    db.commit()
    db.refresh(user)
    return user


def _consume_code(db: Session, email: str, code: str) -> User:
    """Burn a valid code and return the account it was sent to."""
    email = normalize_email(email)
    require_valid_code(db, email, code)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise NotFound("Account")
    account_lock.clear_failures(db, email)
    return user


def verify_otp(db: Session, email: str, code: str) -> User:
    """Burn a valid OTP and activate the account."""
    user = _consume_code(db, email, code)
    user.email_verified = True
    db.flush()
    return user


def authenticate(db: Session, *, email: str, password: str) -> User:
    """Validate credentials with a persisted 5-attempt / 10-minute lockout."""
    email = normalize_email(email)
    account_lock.check_locked(db, email)

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.password_hash or not verify_password(password, user.password_hash):
        account_lock.record_failure(db, email)
        raise Unauthorized("Email or password is incorrect.")

    account_lock.clear_failures(db, email)
    if not user.email_verified:
        raise Forbidden("Please verify your email before signing in.")
    user.last_login_at = _now()
    return user


def refresh(db: Session, refresh_token: str) -> dict:
    payload = decode_token(refresh_token, "refresh")
    if not payload:
        raise Unauthorized("Refresh token is invalid or expired.")
    user = db.get(User, payload["sub"])
    if not user:
        raise Unauthorized("Account no longer exists.")
    return issue_tokens(user)


def request_password_reset(db: Session, email: str) -> str | None:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if not user:
        return None
    token = new_opaque_token()
    user.password_reset_token = token
    user.password_reset_expires = _now() + timedelta(hours=1)
    return token


def reset_password(db: Session, token: str, new_password: str) -> User:
    user = db.scalar(select(User).where(User.password_reset_token == token))
    if not user or not user.password_reset_expires:
        raise ValidationFailed("That reset link is invalid.")
    expires = as_utc(user.password_reset_expires)
    if expires < _now():
        raise ValidationFailed("That reset link has expired.")
    user.password_hash = hash_password(new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    return user
