"""API tests for the invite sign-up flow and the internship engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.database.connection import SessionLocal
from app.models import ReliabilityEvent, TaskAttempt
from tests.conftest import (
    deliverable_values,
    invite_uses,
    set_cycle_start,
    signup,
    verify,
)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_wrong_invite_code_gives_400(client):
    assert signup(client, invite_code="nope").status_code == 400


def test_signup_returns_a_code_and_sets_no_cookie(client):
    response = signup(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert len(body["development_code"]) == 6
    assert "internnet_session" not in response.cookies
    assert client.get("/api/v1/internship/me").status_code == 401


def test_duplicate_email_409_keeps_the_invite_seat(client):
    signup(client)
    assert signup(client).status_code == 409
    assert invite_uses() == 1


def test_wrong_code_400_right_code_signs_in(client):
    code = signup(client).json()["development_code"]
    wrong = client.post(
        "/api/v1/auth/verify-code", json={"email": "ada@example.com", "code": "000000"}
    )
    assert wrong.status_code == 400

    response = client.post(
        "/api/v1/auth/verify-code", json={"email": "ada@example.com", "code": code}
    )
    assert response.status_code == 200
    assert "internnet_session" in response.cookies

    me = client.get("/api/v1/internship/me").json()
    assert me["reliability"] == 100 and me["reliability_stars"] == 5.0
    assert me["email_verified"] is True


def test_code_is_blocked_after_five_wrong_attempts(client):
    code = signup(client).json()["development_code"]
    for _ in range(5):
        client.post("/api/v1/auth/verify-code", json={"email": "ada@example.com", "code": "000000"})
    blocked = client.post(
        "/api/v1/auth/verify-code", json={"email": "ada@example.com", "code": code}
    )
    assert blocked.status_code == 400


def test_login_wrong_password_401_and_unverified_403(client):
    signup(client)
    wrong = client.post(
        "/api/v1/auth/login", json={"email": "ada@example.com", "password": "wrongpassword"}
    )
    assert wrong.status_code == 401
    unverified = client.post(
        "/api/v1/auth/login", json={"email": "ada@example.com", "password": "longpassword1"}
    )
    assert unverified.status_code == 403


def test_login_with_password_sets_the_session(client):
    verify(client)
    client.post("/api/v1/auth/logout")
    client.cookies.clear()

    response = client.post(
        "/api/v1/auth/login", json={"email": "ada@example.com", "password": "longpassword1"}
    )
    assert response.status_code == 200
    assert response.json()["tokens"]["access_token"]
    assert "internnet_session" in response.cookies
    assert client.get("/api/v1/internship/me").status_code == 200


def test_preparation_days_lock_every_task(client):
    verify(client)
    payload = client.get("/api/v1/internship/tasks").json()
    assert payload["current_week"] == 0
    assert len(payload["tasks"]) == 5
    assert all(task["locked"] for task in payload["tasks"])
    assert payload["tasks"][0]["title"] == "Understand the programme"


def test_week_one_opens_on_the_first_monday(client):
    verify(client)
    set_cycle_start(1)
    payload = client.get("/api/v1/internship/tasks").json()
    assert payload["current_week"] == 1
    assert [task["locked"] for task in payload["tasks"]] == [False, True, True, True, True]
    assert payload["tasks"][0]["deliverables"][0]["type"] == "file"


def test_tools_match_the_track(client):
    verify(client)
    names = [tool["name"] for tool in client.get("/api/v1/internship/tools").json()]
    assert any("Git" in name for name in names)
    assert not any("Metabase" in name for name in names)


def test_reliability_event_shows_in_me(client):
    verify(client)
    me = client.get("/api/v1/internship/me").json()
    with SessionLocal() as db:
        db.add(ReliabilityEvent(user_id=me["id"], delta=-10, reason="week 2 missed"))
        db.commit()
    assert client.get("/api/v1/internship/me").json()["reliability"] == 90


def test_submit_review_and_reliability(client):
    verify(client)
    set_cycle_start(1)
    task = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    attempt = client.post(
        f"/api/v1/internship/tasks/{task['id']}/attempts",
        json={"summary": "Week one work", "deliverables": deliverable_values(task)},
    )
    assert attempt.status_code == 201
    body = attempt.json()
    assert body["late"] is False
    assert body["can_edit"] is True

    review = client.post(f"/api/v1/internship/attempts/{body['id']}/review")
    assert review.status_code == 200
    assert review.json()["score"] == 100

    with SessionLocal() as db:
        events = db.query(ReliabilityEvent).all()
        assert len(events) == 1 and events[0].delta == 3
    assert client.get("/api/v1/internship/me").json()["reliability"] == 100


def test_incomplete_submission_fails_with_feedback(client):
    verify(client)
    set_cycle_start(1)
    task = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    attempt = client.post(
        f"/api/v1/internship/tasks/{task['id']}/attempts",
        json={"summary": "Partial work", "deliverables": []},
    ).json()
    review = client.post(f"/api/v1/internship/attempts/{attempt['id']}/review").json()
    assert review["score"] < 70
    assert "Missing" in review["feedback"]
    with SessionLocal() as db:
        assert db.query(ReliabilityEvent).count() == 0


def test_fourth_attempt_is_rejected(client):
    verify(client)
    set_cycle_start(1)
    task = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    for _ in range(3):
        assert (
            client.post(
                f"/api/v1/internship/tasks/{task['id']}/attempts",
                json={"summary": "Try again", "deliverables": deliverable_values(task)},
            ).status_code
            == 201
        )
    fourth = client.post(
        f"/api/v1/internship/tasks/{task['id']}/attempts",
        json={"summary": "One more", "deliverables": deliverable_values(task)},
    )
    assert fourth.status_code == 409


def test_edit_after_the_hour_is_rejected(client):
    verify(client)
    set_cycle_start(1)
    task = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    attempt = client.post(
        f"/api/v1/internship/tasks/{task['id']}/attempts",
        json={"summary": "Draft", "deliverables": deliverable_values(task)},
    ).json()

    with SessionLocal() as db:
        row = db.get(TaskAttempt, attempt["id"])
        row.submitted_at = datetime.now(timezone.utc) - timedelta(hours=2)
        row.edit_until = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    response = client.patch(
        f"/api/v1/internship/attempts/{attempt['id']}",
        json={"summary": "Late edit", "deliverables": deliverable_values(task)},
    )
    assert response.status_code == 409


def test_withdraw_inside_the_window(client):
    verify(client)
    set_cycle_start(1)
    task = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    attempt = client.post(
        f"/api/v1/internship/tasks/{task['id']}/attempts",
        json={"summary": "Draft", "deliverables": deliverable_values(task)},
    ).json()
    withdrawn = client.post(f"/api/v1/internship/attempts/{attempt['id']}/withdraw")
    assert withdrawn.status_code == 200 and withdrawn.json()["withdrawn"] is True
    refreshed = client.get("/api/v1/internship/tasks").json()["tasks"][0]
    assert refreshed["attempts_used"] == 0


def test_late_submission_is_labelled_and_not_counted(client):
    verify(client)
    set_cycle_start(24 * 8)  # week 2: week 1 is past its deadline
    tasks = client.get("/api/v1/internship/tasks").json()
    assert tasks["current_week"] == 2
    previous = tasks["tasks"][0]
    attempt = client.post(
        f"/api/v1/internship/tasks/{previous['id']}/attempts",
        json={"summary": "Late work", "deliverables": deliverable_values(previous)},
    )
    assert attempt.status_code == 201
    body = attempt.json()
    assert body["late"] is True

    review = client.post(f"/api/v1/internship/attempts/{body['id']}/review").json()
    assert review["score"] == 100
    with SessionLocal() as db:
        assert db.query(ReliabilityEvent).count() == 0


def test_future_week_cannot_be_submitted(client):
    verify(client)
    set_cycle_start(1)
    tasks = client.get("/api/v1/internship/tasks").json()["tasks"]
    response = client.post(
        f"/api/v1/internship/tasks/{tasks[1]['id']}/attempts",
        json={"summary": "Early", "deliverables": deliverable_values(tasks[1])},
    )
    assert response.status_code == 409
