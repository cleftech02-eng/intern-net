"""Regression: POST /manager/tick answered 500 whenever it made a decision.

The endpoint declared TickResultOut (id, payload, status, created_at) but
returned the rule dicts from run_tick, which have none of those fields.
"""

from __future__ import annotations

from app.database.connection import SessionLocal
from app.models import ManagerDecision


def signed_in_with_programme(client):
    session = client.post("/api/v1/auth/google/test-session", json={"email": "manager@example.com"})
    assert session.status_code == 200, session.text

    programme = client.post(
        "/api/v1/programmes",
        json={"career_track_slug": "frontend", "duration_months": 6, "collaboration_mode": "hybrid"},
    )
    assert programme.status_code == 201, programme.text
    return session


def test_tick_returns_stored_decisions(client):
    signed_in_with_programme(client)

    response = client.post("/api/v1/manager/tick")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["programme_id"]
    assert body["broadcast_at"]
    for decision in body["decisions"]:
        assert decision["id"]
        assert decision["status"]
        assert decision["created_at"]
        assert isinstance(decision["payload"], dict)

    with SessionLocal() as db:
        stored = db.query(ManagerDecision).count()
    assert stored == len(body["decisions"])


def test_review_pass_still_answers(client):
    signed_in_with_programme(client)
    response = client.post("/api/v1/manager/review")
    assert response.status_code == 200, response.text
    assert "decisions" in response.json()
