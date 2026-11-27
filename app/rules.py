"""Internship business rules.

Pure functions only: no database, no HTTP, no framework imports. Everything
here can be unit-tested directly (BloomSpace Build Guide v2, section 5.4).

Times are stored in UTC and shown in WAT (West Africa Time, UTC+1, no DST).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

WAT = timezone(timedelta(hours=1))

TOTAL_WEEKS = 13  # a 3-month cycle: one task per week
PASS_MARK = 70
MAX_ATTEMPTS = 3
MAX_MISSED = 2  # certificate: at most 2 missed weeks
MISSED_WEEK = -10
EDIT_WINDOW = timedelta(hours=1)  # edit or withdraw after Submit

# Planned difficulty ladder. Content is authored week by week; the stars in the
# database must follow this ladder when those weeks are written.
STARS_LADDER = (1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5)


def as_utc(value: datetime) -> datetime:
    """Treat naive datetimes as UTC so comparisons never mix offsets."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def next_monday_wat(now: datetime) -> datetime:
    """The next Monday 00:00 Nigerian time (a Monday today gives next week's)."""
    local = as_utc(now).astimezone(WAT)
    days = (7 - local.weekday()) % 7 or 7
    return (local + timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)


def week_open(start: datetime, week_no: int) -> datetime:
    """The Monday 00:00 WAT a given week's task opens."""
    return start + timedelta(weeks=week_no - 1)


def deadline_for(opens: datetime) -> datetime:
    """The following Monday 00:00 WAT. There is no extra hour."""
    return opens + timedelta(days=7)


def current_week(start: datetime, now: datetime) -> int:
    """0 = preparation (the first Monday is not here yet), otherwise 1..13."""
    start, now = as_utc(start), as_utc(now)
    if now < start:
        return 0
    return min(TOTAL_WEEKS, int((now - start).total_seconds() // 604800) + 1)


def points_for_pass(submitted_at: datetime, deadline: datetime) -> int:
    """Reliability points earned by a passing attempt (0 when late)."""
    hours_early = (as_utc(deadline) - as_utc(submitted_at)).total_seconds() / 3600
    if hours_early < 0:
        return 0  # late: not counted
    if hours_early >= 48:
        return 3
    if hours_early >= 6:
        return 2
    return 1


def passed(score: int | None) -> bool:
    return score is not None and score >= PASS_MARK


def can_edit(submitted_at: datetime, now: datetime) -> bool:
    return as_utc(now) - as_utc(submitted_at) <= EDIT_WINDOW


def can_attempt(attempts_used: int) -> bool:
    return attempts_used < MAX_ATTEMPTS


def rating_from_events(deltas: list[int]) -> int:
    """Start at 100, apply each change in order, clamping after every event."""
    rating = 100
    for delta in deltas:
        rating = max(0, min(100, rating + delta))
    return rating


def stars_from_rating(rating: int) -> float:
    """100% = 5.0 stars."""
    return rating / 20


def certificate_ok(passed_weeks: int) -> bool:
    return TOTAL_WEEKS - passed_weeks <= MAX_MISSED


def stars_for_week(week_no: int) -> int:
    if not 1 <= week_no <= len(STARS_LADDER):
        raise ValueError("week_no must be between 1 and 13")
    return STARS_LADDER[week_no - 1]
