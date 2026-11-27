"""Authentication tests for this implementation phase.

Covered here: registration OTP activation, password login, account lockout,
and the invitation workflow (single use, expiry, revoke, role rules).
Email transport is disabled in conftest, so the development fallbacks return
the codes and invitation links the assertions need.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.database.connection import SessionLocal
from app.models import Invitation, LoginAttempt, User, VerificationCode

PASSWORD = "longpassword1"
REGISTER = {"full_name": "Grace Hopper", "email": "grace@example.com", "password": PASSWORD}


def register(client, email: str = "grace@example.com"):
    return client.post("/api/v1/auth/register", json={**REGISTER, "email": email})


def register_and_verify(client, email: str = "grace@example.com"):
    body = register(client, email).json()
    response = client.post(
        "/api/v1/auth/verify-otp", json={"email": body["user"]["email"], "code": body["development_code"]}
    )
    assert response.status_code == 200, response.text
    return response.json()["tokens"]


def verify_invited(client, token: str):
    return client.get("/api/v1/auth/invitations/verify", params={"token": token})


def invitation_token(body: dict) -> str:
    from urllib.parse import parse_qs, urlsplit

    return parse_qs(urlsplit(body["development_invite_url"]).query)["token"][0]


# --------------------------------------------------------------------------- #
# Registration OTP
# --------------------------------------------------------------------------- #


def test_register_requires_otp_and_returns_no_session(client):
    body = register(client).json()
    assert len(body["development_code"]) == 6
    assert "tokens" not in body
    assert client.get("/api/v1/users/me").status_code == 401

    blocked = client.post("/api/v1/auth/login", json={"email": REGISTER["email"], "password": PASSWORD})
    assert blocked.status_code == 403


def test_otp_verifies_once_and_activates_the_account(client):
    body = register(client).json()
    email = REGISTER["email"]
    code = body["development_code"]

    first = client.post("/api/v1/auth/verify-otp", json={"email": email, "code": code})
    assert first.status_code == 200
    assert first.json()["user"]["email_verified"] is True
    assert "internnet_session" in first.cookies

    again = client.post("/api/v1/auth/verify-otp", json={"email": email, "code": code})
    assert again.status_code == 400


def test_expired_otp_is_rejected(client):
    body = register(client).json()
    with SessionLocal() as db:
        row = db.query(VerificationCode).filter(VerificationCode.used.is_(False)).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    response = client.post(
        "/api/v1/auth/verify-otp", json={"email": REGISTER["email"], "code": body["development_code"]}
    )
    assert response.status_code == 400


# --------------------------------------------------------------------------- #
# Password login
# --------------------------------------------------------------------------- #


def test_login_uses_only_email_and_password(client):
    register_and_verify(client)
    client.cookies.clear()

    response = client.post("/api/v1/auth/login", json={"email": REGISTER["email"], "password": PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["tokens"]["access_token"]
    assert "development_code" not in body
    assert "internnet_session" in response.cookies
    assert client.get("/api/v1/users/me").json()["email"] == REGISTER["email"]


# --------------------------------------------------------------------------- #
# Lockout
# --------------------------------------------------------------------------- #


def test_five_wrong_passwords_lock_the_email_for_ten_minutes(client):
    register_and_verify(client)
    client.cookies.clear()

    for _ in range(4):
        wrong = client.post(
            "/api/v1/auth/login", json={"email": REGISTER["email"], "password": "definitely-wrong"}
        )
        assert wrong.status_code == 401

    fifth = client.post(
        "/api/v1/auth/login", json={"email": REGISTER["email"], "password": "definitely-wrong"}
    )
    assert fifth.status_code == 423
    details = fifth.json()["error"]
    assert "locked" in details["message"].lower()
    assert details["details"]["retry_after_seconds"] > 0

    with SessionLocal() as db:
        row = db.query(LoginAttempt).filter(LoginAttempt.email == REGISTER["email"]).one()
        assert row.failed_count == 5 and row.locked_until is not None

    # Correct password is still refused while the lock is active.
    locked = client.post(
        "/api/v1/auth/login", json={"email": REGISTER["email"], "password": PASSWORD}
    )
    assert locked.status_code == 423

    # Simulate the ten minutes passing; login recovers without a restart.
    with SessionLocal() as db:
        row = db.query(LoginAttempt).filter(LoginAttempt.email == REGISTER["email"]).one()
        row.locked_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()

    recovered = client.post(
        "/api/v1/auth/login", json={"email": REGISTER["email"], "password": PASSWORD}
    )
    assert recovered.status_code == 200
    assert recovered.json()["tokens"]["access_token"]


def test_successful_password_resets_the_failure_counter(client):
    register_and_verify(client)
    for _ in range(3):
        client.post("/api/v1/auth/login", json={"email": REGISTER["email"], "password": "nope"})

    client.post("/api/v1/auth/login", json={"email": REGISTER["email"], "password": PASSWORD})
    with SessionLocal() as db:
        assert db.query(LoginAttempt).filter(LoginAttempt.email == REGISTER["email"]).count() == 0


# --------------------------------------------------------------------------- #
# Invitations
# --------------------------------------------------------------------------- #


def test_invitation_email_acceptance_and_permissions(client):
    register_and_verify(client, "inviter@example.com")

    created = client.post(
        "/api/v1/auth/invitations",
        json={"email": "invitee@example.com", "role": "candidate"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["invitation"]["status"] == "pending"
    token = invitation_token(body)

    public = verify_invited(client, token)
    assert public.status_code == 200
    assert public.json()["email"] == "invitee@example.com"
    assert public.json()["inviter"] == "Grace Hopper"

    accepted = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": token, "full_name": "Katherine Johnson", "password": "anotherpass1"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["user"]["role"] == "candidate"
    assert accepted.json()["user"]["email_verified"] is True
    assert client.get("/api/v1/users/me").json()["email"] == "invitee@example.com"

    with SessionLocal() as db:
        invitation = db.query(Invitation).one()
        assert invitation.status == "accepted" and invitation.accepted_at is not None
        user = db.query(User).filter(User.email == "invitee@example.com").one()
        assert user.role == "candidate"

    # Single use: the same token cannot create another account.
    replay = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": token, "full_name": "Someone Else", "password": "anotherpass1"},
    )
    assert replay.status_code == 410


def test_invitation_can_be_revoked_and_reports_status(client):
    register_and_verify(client, "inviter@example.com")
    created = client.post(
        "/api/v1/auth/invitations", json={"email": "revoked@example.com", "role": "candidate"}
    ).json()
    token = invitation_token(created)

    revoked = client.post(f"/api/v1/auth/invitations/{created['invitation']['id']}/revoke")
    assert revoked.status_code == 200
    assert revoked.json()["invitation"]["status"] == "revoked"
    assert verify_invited(client, token).status_code == 410
    assert client.get("/api/v1/auth/invitations").json()[0]["status"] == "revoked"


def test_expired_invitation_cannot_be_accepted(client):
    register_and_verify(client, "inviter@example.com")
    created = client.post(
        "/api/v1/auth/invitations", json={"email": "late@example.com", "role": "candidate"}
    ).json()
    token = invitation_token(created)

    with SessionLocal() as db:
        invitation = db.query(Invitation).one()
        invitation.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    response = verify_invited(client, token)
    assert response.status_code == 410
    assert response.json()["error"]["code"] == "invitation_expired"
    with SessionLocal() as db:
        assert db.query(Invitation).one().status == "expired"


def test_invitations_need_authentication_and_admin_role_needs_admin(client):
    assert client.post(
        "/api/v1/auth/invitations", json={"email": "x@example.com", "role": "candidate"}
    ).status_code == 401

    register_and_verify(client, "inviter@example.com")
    forbidden = client.post(
        "/api/v1/auth/invitations", json={"email": "boss@example.com", "role": "admin"}
    )
    assert forbidden.status_code == 403

    duplicate = client.post(
        "/api/v1/auth/invitations", json={"email": "dup@example.com", "role": "candidate"}
    )
    assert duplicate.status_code == 201
    assert client.post(
        "/api/v1/auth/invitations", json={"email": "dup@example.com", "role": "candidate"}
    ).status_code == 409
