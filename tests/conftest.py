"""Test configuration: isolation, a temp SQLite database and helpers.

The guide runs the API tests against a real Postgres database. This machine has
no usable Postgres credentials, so the same tests run against SQLite through
the same SQLAlchemy models. Set TEST_DATABASE_URL to point them at Postgres.
"""

from __future__ import annotations

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="internnet-tests-")
os.environ.setdefault("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_TMP}/test.db"))
# Never let a developer's shell pick the hosted database for a test run.
os.environ["DATABASE_PROVIDER"] = "local"
os.environ["ALLOW_PRODUCTION_DB_IN_DEVELOPMENT"] = "false"
os.environ["ENVIRONMENT"] = "development"
os.environ["SIMULATION_INTERVAL_SECONDS"] = "0"
os.environ["SEED_DEMO_DATA"] = "false"

# A test run must never touch the hosted database, whatever the shell exports.
if "supabase" in os.environ["DATABASE_URL"].lower():
    raise RuntimeError("Refusing to run tests against the hosted database.")
os.environ["BREVO_API_KEY"] = ""
os.environ["SMTP_USER"] = ""
os.environ["SMTP_PASSWORD"] = ""
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-123"
# The TestClient speaks http, so a Secure cookie would never be sent back.
os.environ["COOKIE_SECURE"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import reset as reset_rate_limits  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.connection import SessionLocal, engine  # noqa: E402
from app.database.init_db import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    InternshipCycle,
    Invitation,
    InviteCode,
    LoginAttempt,
    RateLimitCounter,
    ReliabilityEvent,
    TaskAttempt,
    User,
    VerificationCode,
)

SIGNUP = {
    "full_name": "Ada Obi",
    "email": "Ada@Example.com",
    "password": "longpassword1",
    "track": "frontend",
    "invite_code": "dilp123",
}


@pytest.fixture(scope="session", autouse=True)
def prepared_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    init_db()
    yield


@pytest.fixture()
def client():
    reset_rate_limits()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_state():
    reset_rate_limits()
    yield
    with SessionLocal() as db:
        for model in (
            Invitation,
            TaskAttempt,
            ReliabilityEvent,
            InternshipCycle,
            VerificationCode,
            User,
            LoginAttempt,
            RateLimitCounter,
        ):
            db.query(model).delete()
        db.query(InviteCode).update({"uses": 0})
        db.commit()


def signup(client: TestClient, **overrides):
    payload = {**SIGNUP, **overrides}
    return client.post("/api/v1/auth/signup", json=payload)


def verify(client: TestClient, email: str = "ada@example.com", code: str | None = None):
    if code is None:
        code = signup(client, email=email).json()["development_code"]
    return client.post("/api/v1/auth/verify-code", json={"email": email, "code": code})


def invite_uses() -> int:
    with SessionLocal() as db:
        return db.query(InviteCode).filter(InviteCode.code == "DILP123").one().uses


def set_cycle_start(hours_ago: float) -> None:
    from datetime import datetime, timedelta, timezone

    with SessionLocal() as db:
        cycle = db.query(InternshipCycle).filter(InternshipCycle.status == "active").one()
        cycle.start_monday = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
        db.commit()


def deliverable_values(task: dict) -> list[dict]:
    values = []
    for requirement in task["deliverables"]:
        kind = requirement.get("type", "file")
        if kind == "link":
            value = "https://example.com/work/submission"
        elif kind == "file":
            value = "deliverables/week.pdf"
        else:
            value = "Saved output with the required notes"
        values.append({"name": requirement["name"], "type": kind, "value": value})
    return values
