"""Make, email and check one-time codes, and send transactional email.

Only a SHA-256 hash of a code is stored. Codes expire after ten minutes, allow
five attempts and are single-use (BloomSpace Build Guide v2, sections 5.4/11).

Transport order: SMTP (Gmail app password) -> Brevo -> development fallback.
Credentials come only from settings/.env and are never logged.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import APIError, BadRequest
from app.models import VerificationCode
from app.rules import as_utc

logger = logging.getLogger("internnet.email")


def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def hash_token(token: str) -> str:
    """Invitation links store only a hash, exactly like the 6-digit codes."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def issue_code(db: Session, email: str) -> str:
    """Invalidate older codes, store a new hash and return the plain code."""
    db.execute(
        update(VerificationCode)
        .where(VerificationCode.email == email, VerificationCode.used.is_(False))
        .values(used=True)
    )
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(
        VerificationCode(
            email=email,
            code_hash=hash_code(code),
            expires_at=_now() + timedelta(minutes=settings.verification_code_minutes),
        )
    )
    db.flush()
    return code


def _send_via_smtp(to: str, subject: str, text: str, html: str) -> None:
    """Send through any SMTP server (Gmail defaults, app password required)."""
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from or settings.smtp_user or settings.mail_from
    message["To"] = to
    message.set_content(text)
    message.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.ehlo()
            if settings.smtp_starttls:
                server.starttls()
                server.ehlo()
            try:
                server.login(settings.smtp_user, settings.smtp_password)
            except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as exc:
                # Gmail answers a bad password with 535 and then drops the
                # socket. The account password never works: use an app password.
                logger.error(
                    "SMTP login as %s failed (%s). Gmail needs an app password, not the account password.",
                    settings.smtp_user,
                    getattr(exc, "smtp_code", "server closed the connection"),
                )
                raise APIError(
                    502, "email_unavailable", "Could not send the email. Please try again."
                ) from exc
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("SMTP send to %s failed: %s", to, exc)
        raise APIError(502, "email_unavailable", "Could not send the email. Please try again.") from exc


def _send_via_brevo(to: str, subject: str, html: str) -> None:
    payload = {
        "sender": {"email": settings.mail_from, "name": settings.app_name},
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": html,
    }
    try:
        response = httpx.post(
            settings.brevo_url,
            headers={"api-key": settings.brevo_api_key, "content-type": "application/json"},
            json=payload,
            timeout=10,
        )
    except httpx.HTTPError as exc:  # network failure is not the student's fault
        logger.warning("Brevo request failed: %s", exc)
        raise APIError(502, "email_unavailable", "Could not send the email. Please try again.") from exc

    if response.status_code >= 300:
        # Brevo explains a rejection in the body (unverified sender, bad key).
        # Log the reason, never the key, so an operator can fix it from the log.
        try:
            body = response.json()
            reason = str(body.get("message") or body.get("code") or "")[:300]
        except ValueError:
            reason = response.text[:300]
        logger.warning("Brevo rejected a send with status %s: %s", response.status_code, reason)
        raise APIError(502, "email_unavailable", "Could not send the email. Please try again.")


def deliver_email(to: str, subject: str, text: str, html: str) -> bool:
    """Send an email: Brevo first, then SMTP. True when a provider accepted it.

    Brevo goes first because it is an HTTPS API: it works on hosts that block
    outbound SMTP ports, and a broken SMTP login can no longer stop an email
    the API would have delivered. A provider is only skipped when it is not
    configured at all.
    """
    attempts: list[str] = []

    if settings.brevo_api_key:
        try:
            _send_via_brevo(to, subject, html)
            return True
        except APIError:
            attempts.append("brevo")

    if settings.smtp_configured:
        try:
            _send_via_smtp(to, subject, text, html)
            return True
        except APIError:
            attempts.append("smtp")

    if settings.environment == "production":
        logger.error("Email delivery failed (tried: %s).", ", ".join(attempts) or "nothing configured")
        raise APIError(502, "email_unavailable", "Could not send the email. Please try again.")

    if attempts:
        # Local development: the caller hands the code back to the UI instead.
        logger.error("Email delivery via %s failed; no email was sent.", ", ".join(attempts))
    else:
        logger.warning("No SMTP settings or BREVO_API_KEY: email to %s was not sent.", to)
    return False


def _layout(heading: str, body: str, cta_label: str, url: str, footnote: str) -> str:
    return (
        "<div style=\"font-family:system-ui,-apple-system,'Segoe UI',sans-serif;"
        "max-width:520px;margin:0 auto;padding:28px;color:#111827\">"
        f"<h1 style=\"font-size:20px;margin:0 0 12px\">{escape(heading)}</h1>"
        f"<p style=\"font-size:14px;line-height:1.6;color:#374151\">{body}</p>"
        f"<p style=\"margin:24px 0\"><a href=\"{escape(url, quote=True)}\" "
        "style=\"background:#111827;color:#ffffff;padding:11px 18px;border-radius:8px;"
        f"text-decoration:none;font-size:14px;font-weight:600\">{escape(cta_label)}</a></p>"
        f"<p style=\"font-size:12px;line-height:1.6;color:#6b7280\">{escape(footnote)}</p>"
        "</div>"
    )


def send_code_email(email: str, code: str) -> bool:
    """Email the 6-digit registration/verification code."""
    minutes = settings.verification_code_minutes
    subject = "Your Intern-Net verification code"
    text = (
        f"Your Intern-Net verification code is {code}.\n\n"
        f"It expires in {minutes} minutes. If you did not ask for this, ignore this email."
    )
    html = (
        f"<p>Your verification code is <b style=\"font-size:18px;letter-spacing:2px\">{code}</b>.</p>"
        f"<p>It expires in {minutes} minutes. If you did not ask for this, ignore this email.</p>"
    )
    return deliver_email(email, subject, text, html)


def send_invitation_email(email: str, inviter: str, url: str, hours: int) -> bool:
    """Email an invitation to join Intern-Net."""
    subject = f"{inviter} invited you to Intern-Net"
    text = (
        f"{inviter} invited you to join Intern-Net.\n\n"
        f"Accept the invitation and set up your account:\n\n{url}\n\n"
        f"The link expires in {hours} hours and can only be used once."
    )
    html = _layout(
        "You are invited to Intern-Net",
        f"{escape(inviter)} invited you to join a simulated workplace where your work is "
        "reviewed against real delivery standards.",
        "Accept the invitation",
        url,
        f"This invitation expires in {hours} hours and can only be used once.",
    )
    return deliver_email(email, subject, text, html)


def issue_and_send(db: Session, email: str) -> str | None:
    """Store a fresh code and email it. Returns the code only in development."""
    code = issue_code(db, email)
    delivered = send_code_email(email, code)
    if settings.environment == "production" or delivered:
        return None
    return code  # local development: the UI shows the code instead of sending it


def check_code(db: Session, email: str, code: str) -> bool:
    """Compare in constant time, count the attempt, and burn the code on success."""
    row = db.scalar(
        select(VerificationCode)
        .where(VerificationCode.email == email, VerificationCode.used.is_(False))
        .order_by(VerificationCode.expires_at.desc())
        .limit(1)
    )
    if row is None:
        return False
    if as_utc(row.expires_at) < _now() or row.attempts >= settings.max_verification_attempts:
        return False

    # Commit the attempt count before the caller can raise: an error response
    # rolls the request session back, and a wasted guess must still be counted.
    row.attempts += 1
    db.commit()
    if not secrets.compare_digest(row.code_hash, hash_code(code.strip())):
        return False

    row.used = True
    db.commit()
    return True


def require_valid_code(db: Session, email: str, code: str) -> None:
    if not check_code(db, email, code):
        raise BadRequest("Wrong or expired code")
