"""Google authentication scenarios.

Every scenario goes through the same service the browser client will use. The
token checks mock Google's tokeninfo answer, because a real ID token needs a
browser and a Google project; the account rules underneath are the real ones.
"""

from __future__ import annotations

import httpx

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models import User


def tokeninfo(status: int, payload: dict) -> httpx.Response:
    request = httpx.Request("GET", "https://oauth2.googleapis.com/tokeninfo")
    return httpx.Response(status, json=payload, request=request)


def claims(**overrides) -> dict:
    return {
        "email": "new.google@example.com",
        "email_verified": "true",
        "aud": settings.google_client_id,
        "sub": "google-sub-1",
        "name": "New Google",
        **overrides,
    }


def sign_in_with_token(client, payload: dict, monkeypatch):
    monkeypatch.setattr("app.google_auth.httpx.get", lambda *a, **k: tokeninfo(200, payload))
    return client.post("/api/v1/auth/google/session", json={"id_token": "a" * 40})


def test_valid_token_creates_a_verified_account(client, monkeypatch):
    response = sign_in_with_token(client, claims(), monkeypatch)
    assert response.status_code == 200, response.text
    assert "internnet_session" in response.cookies
    assert response.json()["user"]["email_verified"] is True
    assert client.get("/api/v1/users/me").status_code == 200

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "new.google@example.com").one()
        assert user.email_verified is True
        assert user.google_id == "google-sub-1"
        assert user.password_hash == ""


def test_returning_google_user_reuses_the_same_account(client, monkeypatch):
    first = sign_in_with_token(client, claims(), monkeypatch)
    second = sign_in_with_token(client, claims(), monkeypatch)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["user"]["id"] == second.json()["user"]["id"]

    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "new.google@example.com").count() == 1


def test_existing_password_account_is_linked_and_verified(client, monkeypatch):
    registered = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Existing Person", "email": "existing@example.com", "password": "longpassword1"},
    )
    assert registered.status_code == 201
    user_id = registered.json()["user"]["id"]
    assert registered.json()["user"]["email_verified"] is False

    response = sign_in_with_token(
        client, claims(email="Existing@Example.com", sub="google-sub-existing"), monkeypatch
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["id"] == user_id
    assert response.json()["user"]["email_verified"] is True

    with SessionLocal() as db:
        user = db.get(User, user_id)
        assert user.google_id == "google-sub-existing"
        assert db.query(User).filter(User.email == "existing@example.com").count() == 1


def test_invalid_token_is_rejected(client, monkeypatch):
    monkeypatch.setattr(
        "app.google_auth.httpx.get", lambda *a, **k: tokeninfo(401, {"error": "invalid_token"})
    )
    response = client.post("/api/v1/auth/google/session", json={"id_token": "a" * 40})
    assert response.status_code == 400
    assert "internnet_session" not in response.cookies


def test_expired_token_is_rejected(client, monkeypatch):
    payload = {"error": "invalid_token", "error_description": "Token expired"}
    monkeypatch.setattr("app.google_auth.httpx.get", lambda *a, **k: tokeninfo(400, payload))
    response = client.post("/api/v1/auth/google/session", json={"id_token": "a" * 40})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_request"


def test_unverified_google_email_is_rejected(client, monkeypatch):
    response = sign_in_with_token(client, claims(email_verified="false"), monkeypatch)
    assert response.status_code == 401
    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "new.google@example.com").count() == 0


def test_token_for_another_client_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "our-client-id.apps.googleusercontent.com")
    response = sign_in_with_token(client, claims(aud="someone-else.apps.googleusercontent.com"), monkeypatch)
    assert response.status_code == 401


def test_duplicate_google_subject_is_rejected(client):
    first = client.post(
        "/api/v1/auth/google/test-session",
        json={"email": "first@example.com", "sub": "shared-sub"},
    )
    assert first.status_code == 200

    second = client.post(
        "/api/v1/auth/google/test-session",
        json={"email": "second@example.com", "sub": "shared-sub"},
    )
    assert second.status_code == 409
    assert "already linked" in second.json()["error"]["message"]

    with SessionLocal() as db:
        assert db.query(User).filter(User.email == "second@example.com").count() == 0


def test_email_linked_to_another_subject_is_rejected(client):
    first = client.post(
        "/api/v1/auth/google/test-session",
        json={"email": "linked@example.com", "sub": "original-sub"},
    )
    assert first.status_code == 200

    second = client.post(
        "/api/v1/auth/google/test-session",
        json={"email": "linked@example.com", "sub": "different-sub"},
    )
    assert second.status_code == 409
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "linked@example.com").one()
        assert user.google_id == "original-sub"


def test_google_unreachable_returns_503(client, monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("no route to Google")

    monkeypatch.setattr("app.google_auth.httpx.get", fail)
    response = client.post("/api/v1/auth/google/session", json={"id_token": "a" * 40})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "google_unreachable"


def test_test_endpoints_disappear_in_production(client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    response = client.post(
        "/api/v1/auth/google/test-session", json={"email": "prod@example.com"}
    )
    assert response.status_code == 404
