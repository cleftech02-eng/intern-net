"""Internship engine: invite codes, cycles, attempts and reliability.

Rules live in ``app.rules`` as pure functions; this module only loads and
stores data. The reviewer is deterministic and rule-based on purpose: no
external AI model is called anywhere in Intern-Net.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadRequest, Conflict, Forbidden, NotFound, Unauthorized, ValidationFailed
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.email_codes import issue_and_send, require_valid_code
from app.google_auth import google_subject, verify_google_token
from app.models import (
    CareerTrack,
    InternshipCycle,
    InternshipTask,
    InviteCode,
    ReliabilityEvent,
    TaskAttempt,
    Tool,
    User,
)
from app.rules import (
    EDIT_WINDOW,
    MAX_ATTEMPTS,
    PASS_MARK,
    as_utc,
    certificate_ok,
    current_week,
    deadline_for,
    next_monday_wat,
    passed,
    points_for_pass,
    rating_from_events,
    stars_from_rating,
    week_open,
)
from app.schemas.internship import AttemptIn, GoogleIn, InviteSignupIn

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def track_slug(user: User) -> str | None:
    if user.career_track is not None:
        return user.career_track.slug
    return None


def issue_tokens(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id),
        "refresh_token": create_refresh_token(user.id),
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


# --------------------------------------------------------------------------- #
# Invite codes
# --------------------------------------------------------------------------- #


def use_invite_code(db: Session, raw_code: str) -> str:
    """Seat-check and consume in one statement, so two sign-ups cannot race."""
    normalized = raw_code.strip().upper()
    used = db.execute(
        update(InviteCode)
        .where(
            InviteCode.code == normalized,
            InviteCode.uses < InviteCode.max_uses,
            (InviteCode.expires_at.is_(None)) | (InviteCode.expires_at > _now()),
        )
        .values(uses=InviteCode.uses + 1)
        .returning(InviteCode.code)
    ).fetchone()
    if used is None:
        raise BadRequest("Invalid or used-up invite code")
    return used[0]


def _resolve_track(db: Session, slug: str) -> CareerTrack:
    track = db.scalar(select(CareerTrack).where(CareerTrack.slug == slug, CareerTrack.is_active.is_(True)))
    if track is None:
        raise ValidationFailed("Unknown career track.")
    return track


# --------------------------------------------------------------------------- #
# Sign-up, verification and login
# --------------------------------------------------------------------------- #


def ensure_cycle(db: Session, user: User, *, start: datetime | None = None) -> InternshipCycle:
    cycle = db.scalar(
        select(InternshipCycle).where(
            InternshipCycle.user_id == user.id, InternshipCycle.status == "active"
        )
    )
    if cycle is not None:
        return cycle
    cycle = InternshipCycle(
        user_id=user.id,
        duration_months=3,
        start_monday=start or next_monday_wat(_now()),
        status="active",
    )
    db.add(cycle)
    db.flush()
    return cycle


def register(db: Session, payload: InviteSignupIn) -> tuple[User, str | None]:
    """Create an unverified account and email a code. No login yet."""
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("That email is already registered")

    track = _resolve_track(db, payload.track)
    use_invite_code(db, payload.invite_code)  # 400 when invalid or used up

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        career_track_id=track.id,
        email_verified=False,
        role="candidate",
    )
    db.add(user)
    db.flush()

    development_code = issue_and_send(db, email)
    return user, development_code


def verify_account(db: Session, email: str, code: str) -> User:
    email = email.strip().lower()
    require_valid_code(db, email, code)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise NotFound("Account")
    user.email_verified = True
    ensure_cycle(db, user)
    db.flush()
    return user


def sign_in(db: Session, email: str, password: str) -> User:
    """Delegate to the single authentication service (lockout included)."""
    from app.services import auth_service

    return auth_service.authenticate(db, email=email, password=password)


def google_sign_in(db: Session, payload: GoogleIn) -> str | None:
    """Google proves the email, but we still email our own code before login."""
    return google_sign_in_with_claims(
        db, verify_google_token(payload.id_token), payload.track, payload.invite_code
    )


def google_sign_in_with_claims(
    db: Session,
    claims: dict,
    track_slug: str | None,
    invite_code: str | None,
) -> str | None:
    """The invite-code Google flow, from claims that were already verified."""
    from app.services import auth_service  # local import keeps the modules acyclic

    email = str(claims["email"]).strip().lower()

    # Same identity rules as the password/Google session flow.
    user = auth_service.find_google_account(db, email, claims)
    if user is None:
        if not track_slug or not invite_code:
            raise BadRequest("Choose a track and enter an invite code to sign up")
        track = _resolve_track(db, track_slug)
        use_invite_code(db, invite_code)
        user = User(
            full_name=str(claims.get("name") or email),
            email=email,
            password_hash="",
            career_track_id=track.id,
            email_verified=False,
            role="candidate",
            google_id=google_subject(claims),
        )
        db.add(user)
        db.flush()
    elif user.google_id is None:
        user.google_id = google_subject(claims)
        db.flush()

    return issue_and_send(db, email)


# --------------------------------------------------------------------------- #
# Reliability
# --------------------------------------------------------------------------- #


def reliability(db: Session, user: User) -> int:
    deltas = list(
        db.scalars(
            select(ReliabilityEvent.delta)
            .where(ReliabilityEvent.user_id == user.id)
            .order_by(ReliabilityEvent.created_at, ReliabilityEvent.id)
        ).all()
    )
    return rating_from_events(deltas)


def passed_weeks(db: Session, user: User) -> int:
    rows = db.execute(
        select(InternshipTask.week_no, func.max(TaskAttempt.score))
        .join(TaskAttempt, TaskAttempt.task_id == InternshipTask.id)
        .where(
            TaskAttempt.user_id == user.id,
            TaskAttempt.withdrawn.is_(False),
            TaskAttempt.late.is_(False),
        )
        .group_by(InternshipTask.week_no)
    ).all()
    return sum(1 for _, best in rows if passed(best))


# --------------------------------------------------------------------------- #
# Reviewer (deterministic, no AI service)
# --------------------------------------------------------------------------- #


def _value_ok(kind: str, value: str | None) -> bool:
    value = (value or "").strip()
    if not value:
        return False
    if kind == "link":
        parsed = urlparse(value)
        return parsed.scheme == "https" and bool(parsed.netloc)
    return True


def score_submission(required: list, submitted: list) -> tuple[int, str]:
    """Score 0-100 by verified deliverables, with readable feedback."""
    provided = {
        str(item.get("name", "")).strip().lower(): item
        for item in submitted
        if isinstance(item, dict)
    }
    missing: list[str] = []
    for requirement in required:
        if not isinstance(requirement, dict):
            continue
        name = str(requirement.get("name", "")).strip()
        kind = str(requirement.get("type", "file")).strip().lower()
        item = provided.get(name.lower()) or {}
        if not _value_ok(kind, str(item.get("value", ""))):
            missing.append(name)

    total = len(required)
    if total == 0:
        return 100, "No deliverables were required for this task."
    score = int(round(100 * (total - len(missing)) / total))
    if missing:
        return score, (
            f"Missing or invalid deliverables: {', '.join(missing)}. "
            "Upload a file, use an https link, or save the tool output, then resubmit."
        )
    return score, f"All {total} deliverables verified. Pass mark is {PASS_MARK}."


def _apply_review(db: Session, user: User, attempt: TaskAttempt, cycle: InternshipCycle) -> None:
    task = db.get(InternshipTask, attempt.task_id)
    if task is None:
        return
    score, feedback = score_submission(task.deliverables or [], attempt.submission or [])
    attempt.score = score
    attempt.feedback = feedback
    attempt.reviewed_by = "ai"

    if attempt.late or not passed(score):
        db.flush()
        return

    deadline = deadline_for(week_open(cycle.start_monday, task.week_no))
    points = points_for_pass(as_utc(attempt.submitted_at), deadline)
    reason = f"week {task.week_no} passed"
    already = db.scalar(
        select(ReliabilityEvent).where(
            ReliabilityEvent.user_id == user.id, ReliabilityEvent.reason == reason
        )
    )
    if already is None and points:
        db.add(ReliabilityEvent(user_id=user.id, delta=points, reason=reason))
    db.flush()


def review_due_attempts(db: Session, user: User, cycle: InternshipCycle) -> None:
    """Score attempts whose one-hour edit window has closed."""
    now = _now()
    due = db.scalars(
        select(TaskAttempt).where(
            TaskAttempt.user_id == user.id,
            TaskAttempt.score.is_(None),
            TaskAttempt.withdrawn.is_(False),
            TaskAttempt.edit_until <= now,
        )
    ).all()
    for attempt in due:
        _apply_review(db, user, attempt, cycle)


# --------------------------------------------------------------------------- #
# Tasks and attempts
# --------------------------------------------------------------------------- #


def _active_cycle(db: Session, user: User) -> InternshipCycle:
    cycle = db.scalar(
        select(InternshipCycle).where(
            InternshipCycle.user_id == user.id, InternshipCycle.status == "active"
        )
    )
    if cycle is None:
        cycle = ensure_cycle(db, user)
    return cycle


def _task_for_user(db: Session, user: User, task_id: str) -> InternshipTask:
    task = db.get(InternshipTask, task_id)
    slug = track_slug(user)
    if task is None or slug is None or task.track != slug:
        raise NotFound("Task")
    return task


def _attempt_for_user(db: Session, user: User, attempt_id: str) -> TaskAttempt:
    attempt = db.get(TaskAttempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise NotFound("Attempt")
    return attempt


def tasks_payload(db: Session, user: User) -> dict:
    cycle = _active_cycle(db, user)
    review_due_attempts(db, user, cycle)
    week = current_week(cycle.start_monday, _now())
    slug = track_slug(user)
    tasks = list(
        db.scalars(
            select(InternshipTask).where(InternshipTask.track == slug).order_by(InternshipTask.week_no)
        ).all()
    )

    items = []
    for task in tasks:
        opens = week_open(cycle.start_monday, task.week_no)
        deadline = deadline_for(opens)
        attempts = list(
            db.scalars(
                select(TaskAttempt)
                .where(TaskAttempt.user_id == user.id, TaskAttempt.task_id == task.id)
                .order_by(TaskAttempt.attempt_no)
            ).all()
        )
        live = [a for a in attempts if not a.withdrawn]
        scores = [a.score for a in live if a.score is not None]
        items.append(
            {
                "id": task.id,
                "week_no": task.week_no,
                "title": task.title,
                "brief": task.brief,
                "stars": task.stars,
                "deliverables": task.deliverables or [],
                "rubric": task.rubric,
                "locked": task.week_no != week,
                "opens_at": as_utc(opens),
                "deadline": as_utc(deadline),
                "attempts_used": len(live),
                "attempts_left": max(0, MAX_ATTEMPTS - len(live)),
                "best_score": max(scores) if scores else None,
                "passed": any(passed(s) for s in scores),
            }
        )

    return {
        "current_week": week,
        "opens_at": as_utc(cycle.start_monday),
        "pass_mark": PASS_MARK,
        "tasks": items,
    }


def tools_payload(db: Session, user: User) -> list[Tool]:
    slug = track_slug(user)
    if slug is None:
        return []
    return list(db.scalars(select(Tool).where(Tool.track == slug).order_by(Tool.name)).all())


def submit_attempt(db: Session, user: User, task_id: str, payload: AttemptIn) -> TaskAttempt:
    task = _task_for_user(db, user, task_id)
    cycle = _active_cycle(db, user)
    week = current_week(cycle.start_monday, _now())
    if week == 0:
        raise Conflict("The first Monday has not arrived yet: these are preparation days.")
    if task.week_no > week:
        raise Conflict("This week is locked.")

    live = db.scalar(
        select(func.count())
        .select_from(TaskAttempt)
        .where(
            TaskAttempt.user_id == user.id,
            TaskAttempt.task_id == task.id,
            TaskAttempt.withdrawn.is_(False),
        )
    )
    live = int(live or 0)
    if live >= MAX_ATTEMPTS:
        raise Conflict("You have used all three attempts for this task.")

    now = _now()
    deadline = deadline_for(week_open(cycle.start_monday, task.week_no))
    attempt = TaskAttempt(
        user_id=user.id,
        task_id=task.id,
        attempt_no=live + 1,
        submitted_at=now,
        edit_until=now + EDIT_WINDOW,
        summary=payload.summary,
        submission=[item.model_dump() for item in payload.deliverables],
        late=now > as_utc(deadline),
    )
    db.add(attempt)
    db.flush()
    return attempt


def edit_attempt(db: Session, user: User, attempt_id: str, payload: AttemptIn) -> TaskAttempt:
    attempt = _attempt_for_user(db, user, attempt_id)
    if attempt.withdrawn:
        raise Conflict("This attempt was withdrawn.")
    if attempt.score is not None:
        raise Conflict("This attempt has already been reviewed.")
    if _now() - as_utc(attempt.submitted_at) > EDIT_WINDOW:
        raise Conflict("The one-hour edit window for this attempt has closed.")
    attempt.summary = payload.summary
    attempt.submission = [item.model_dump() for item in payload.deliverables]
    db.flush()
    return attempt


def withdraw_attempt(db: Session, user: User, attempt_id: str) -> TaskAttempt:
    attempt = _attempt_for_user(db, user, attempt_id)
    if attempt.withdrawn:
        return attempt
    if attempt.score is not None:
        raise Conflict("This attempt has already been reviewed.")
    if _now() - as_utc(attempt.submitted_at) > EDIT_WINDOW:
        raise Conflict("The one-hour window to withdraw this attempt has closed.")
    attempt.withdrawn = True
    db.flush()
    return attempt


def send_for_review(db: Session, user: User, attempt_id: str) -> TaskAttempt:
    attempt = _attempt_for_user(db, user, attempt_id)
    if attempt.withdrawn:
        raise Conflict("This attempt was withdrawn.")
    if attempt.score is not None:
        return attempt
    cycle = _active_cycle(db, user)
    _apply_review(db, user, attempt, cycle)
    return attempt


def me_payload(db: Session, user: User) -> dict:
    cycle = _active_cycle(db, user)
    review_due_attempts(db, user, cycle)
    passed_count = passed_weeks(db, user)
    rating = reliability(db, user)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "track": track_slug(user),
        "email_verified": user.email_verified,
        "reliability": rating,
        "reliability_stars": stars_from_rating(rating),
        "current_week": current_week(cycle.start_monday, _now()),
        "passed_weeks": passed_count,
        "certificate_ok": certificate_ok(passed_count),
    }
