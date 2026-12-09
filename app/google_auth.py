"""Check a Google sign-in token on the server.

The browser is never believed about who the student is: Google's signed
token is verified here (BloomSpace Build Guide v2, section 5.4). We exchange
the ID token at Google's tokeninfo endpoint rather than shipping a JWKS
parser, so the client ID audience and expiry are checked by Google.
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import settings
from app.core.exceptions import APIError, BadRequest, Unauthorized

logger = logging.getLogger("internnet.google")


def google_subject(claims: dict) -> str | None:
    """Google's stable account id, or None when the claims carry no subject."""
    value = str(claims.get("sub") or "").strip()
    return value or None


def verify_google_token(token: str) -> dict:
    """Return Google's claims (email, name, sub) or raise 401/503."""
    try:
        response = httpx.get(
            settings.google_tokeninfo_url,
            params={"id_token": token},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        logger.warning("Google tokeninfo unreachable: %s", exc)
        raise APIError(503, "google_unreachable", "Could not reach Google. Try again.") from exc

    if response.status_code == 401:
        raise BadRequest("Invalid Google sign-in")
    if response.status_code >= 300:
        raise BadRequest("Invalid Google sign-in")

    try:
        claims = response.json()
    except ValueError as exc:
        raise BadRequest("Invalid Google sign-in") from exc

    if settings.google_client_id and claims.get("aud") != settings.google_client_id:
        raise Unauthorized("Invalid Google sign-in")
    if str(claims.get("email_verified", "")).lower() not in ("true", "1"):
        raise Unauthorized("Your Google email is not verified")
    if not claims.get("email"):
        raise Unauthorized("Invalid Google sign-in")
    return claims
