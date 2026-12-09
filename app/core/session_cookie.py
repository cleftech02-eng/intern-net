"""The one place that decides how the session cookie is written.

Every sign-in path (password, OTP, invitation, Google) must agree on the cookie
flags, or a browser will hold one cookie for some flows and not others.
"""

from __future__ import annotations

from fastapi import Response

from app.core.config import settings


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=settings.cookie_secure_effective,
        max_age=settings.session_days * 24 * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=settings.cookie_secure_effective,
    )
