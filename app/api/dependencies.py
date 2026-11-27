"""Request dependencies for authentication and programme context."""

from __future__ import annotations

from fastapi import Cookie, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import Forbidden, NotFound, Unauthorized
from app.core.security import decode_token
from app.database.connection import get_db
from app.models import Programme, User


def get_current_user(
    authorization: str | None = Header(default=None),
    session_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    db: Session = Depends(get_db),
) -> User:
    """Accept either a bearer token or the httpOnly login cookie."""
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    elif session_token:
        token = session_token

    if not token:
        raise Unauthorized()
    payload = decode_token(token, "access")
    if not payload:
        raise Unauthorized("Your session has expired. Please sign in again.")
    user = db.get(User, payload["sub"])
    if not user:
        raise Unauthorized("Account no longer exists.")
    return user


def get_current_programme(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Programme:
    programme = db.scalar(
        select(Programme)
        .where(Programme.user_id == user.id, Programme.status == "active")
        .order_by(Programme.created_at.desc())
        .limit(1)
    )
    if not programme:
        raise NotFound("Active programme")
    return programme


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise Forbidden("Administrator access required.")
    return user
