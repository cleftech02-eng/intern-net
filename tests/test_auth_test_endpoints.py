"""Development-only Google sign-in and email endpoints."""

from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models import User


def test_google_test_session_creates_an_account_and_signs_in(client: TestClient):
    response = client.post(
        "/api/v1/auth/google/test-session",
        json={"email": "Google.Tester@Example.com", "full_name": "Google Tester"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "google.tester@example.com"
    assert "internnet_session" in response.cookies or "internnet_session" in client.cookies

    me = client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["email"] == "google.tester@example.com"

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "google.tester@example.com").one()
        assert user.email_verified is True
        assert user.google_id.startswith("test-")


def test_google_test_session_reuses_the_existing_account(client: TestClient):
    first = client.post("/api/v1/auth/google/test-session", json={"email": "repeat@example.com"})
    second = client.post("/api/v1/auth/google/test-session", json={"email": "repeat@example.com"})
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["user"]["id"] == second.json()["user"]["id"]


def test_google_test_signup_needs_a_valid_invite_code(client: TestClient):
    response = client.post(
        "/api/v1/auth/google/test-signup",
        json={
            "email": "invited-google@example.com",
            "track": "frontend",
            "invite_code": "not-a-real-code",
        },
    )
    assert response.status_code == 400


def test_google_test_signup_then_verify_code(client: TestClient):
    signup = client.post(
        "/api/v1/auth/google/test-signup",
        json={"email": "invited-google@example.com", "track": "frontend", "invite_code": "dilp123"},
    )
    assert signup.status_code == 201
    code = signup.json()["development_code"]
    assert code and len(code) == 6

    client.cookies.clear()
    verified = client.post(
        "/api/v1/auth/verify-code", json={"email": "invited-google@example.com", "code": code}
    )
    assert verified.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 200


def test_email_config_reports_the_transport(client: TestClient):
    response = client.get("/api/v1/auth/email/config")
    assert response.status_code == 200
    body = response.json()
    assert body["transport"] in {"brevo", "smtp", "none"}
    assert body["delivery_available"] is False  # the tests configure no provider


def test_email_test_returns_the_code_when_no_provider_is_configured(client: TestClient):
    response = client.post("/api/v1/auth/email/test", json={"email": "mail-test@example.com"})
    assert response.status_code == 200
    body = response.json()
    assert body["delivered"] is False
    assert body["transport"] == "none"
    assert len(body["development_code"]) == 6


def test_test_endpoints_disappear_when_disabled(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "test_endpoints", False)

    assert client.get("/api/v1/auth/email/config").status_code == 404
    assert client.post("/api/v1/auth/email/test", json={"email": "x@example.com"}).status_code == 404
    assert (
        client.post("/api/v1/auth/google/test-session", json={"email": "x@example.com"}).status_code == 404
    )
    assert (
        client.post(
            "/api/v1/auth/google/test-signup",
            json={"email": "x@example.com", "track": "frontend", "invite_code": "dilp123"},
        ).status_code
        == 404
    )
