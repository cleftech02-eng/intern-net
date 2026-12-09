"""Session creation, cookie flags, authorization and protected endpoints."""

from __future__ import annotations

import jwt
from starlette.responses import Response

from app.core.config import settings
from app.core.session_cookie import clear_session_cookie, set_session_cookie


def cookie_header(response) -> str:
    return response.headers["set-cookie"].lower()


def test_google_session_sets_an_httponly_lax_cookie(client):
    response = client.post(
        "/api/v1/auth/google/test-session", json={"email": "cookie@example.com"}
    )
    assert response.status_code == 200
    header = cookie_header(response)
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "secure" not in header  # development runs on plain http
    assert "path=/" in header


def test_production_cookie_flags_are_secure_and_mirrored_on_logout(monkeypatch):
    monkeypatch.setattr(settings, "cookie_secure", True)
    monkeypatch.setattr(settings, "session_cookie_samesite", "none")
    response = Response()
    set_session_cookie(response, "token-value")
    header = response.headers["set-cookie"].lower()
    assert "secure" in header and "samesite=none" in header and "httponly" in header

    clearing = Response()
    clear_session_cookie(clearing)
    cleared = clearing.headers["set-cookie"].lower()
    assert "secure" in cleared and "samesite=none" in cleared
    assert 'max-age=0' in cleared or 'expires=' in cleared


def test_samesite_none_forces_secure(client, monkeypatch):
    # Browsers drop SameSite=None without Secure, so the helper upgrades it.
    monkeypatch.setattr(settings, "cookie_secure", False)
    monkeypatch.setattr(settings, "session_cookie_samesite", "none")
    response = Response()
    set_session_cookie(response, "token-value")
    assert "secure" in response.headers["set-cookie"].lower()


def test_protected_endpoint_needs_a_token(client):
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401

    signed_in = client.post(
        "/api/v1/auth/google/test-session", json={"email": "protected@example.com"}
    )
    assert signed_in.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 200

    token = signed_in.json()["tokens"]["access_token"]
    client.cookies.clear()
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_expired_access_token_is_rejected(client):
    signed_in = client.post(
        "/api/v1/auth/google/test-session", json={"email": "expired-token@example.com"}
    )
    user_id = signed_in.json()["user"]["id"]
    expired = jwt.encode(
        {"sub": user_id, "type": "access", "iat": 1, "exp": 1, "jti": "expired"},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    client.cookies.clear()
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_refresh_token_cannot_be_used_as_an_access_token(client):
    signed_in = client.post(
        "/api/v1/auth/google/test-session", json={"email": "refresh@example.com"}
    )
    refresh_token = signed_in.json()["tokens"]["refresh_token"]
    client.cookies.clear()
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {refresh_token}"})
    assert response.status_code == 401

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]


def test_logout_clears_the_session_cookie(client):
    signed_in = client.post(
        "/api/v1/auth/google/test-session", json={"email": "logout@example.com"}
    )
    assert signed_in.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 200

    logout = client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 401
