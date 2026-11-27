"""Pure rule tests: no database, no HTTP (guide, section 5.4)."""

from datetime import datetime, timedelta, timezone

from app.rules import (
    MISSED_WEEK,
    can_attempt,
    can_edit,
    certificate_ok,
    current_week,
    deadline_for,
    next_monday_wat,
    passed,
    points_for_pass,
    rating_from_events,
    stars_for_week,
    stars_from_rating,
)

D = datetime(2026, 11, 30, tzinfo=timezone.utc)


def test_reliability_tiers():
    assert points_for_pass(D - timedelta(hours=50), D) == 3
    assert points_for_pass(D - timedelta(hours=10), D) == 2
    assert points_for_pass(D - timedelta(hours=2), D) == 1


def test_late_is_not_counted():
    assert points_for_pass(D + timedelta(minutes=1), D) == 0


def test_pass_mark_is_70():
    assert passed(70) and not passed(69) and not passed(None)


def test_rating_is_clamped_after_each_event():
    assert rating_from_events([3, -10]) == 90  # not 93


def test_rating_never_leaves_the_range():
    assert rating_from_events([MISSED_WEEK] * 20) == 0
    assert rating_from_events([3] * 5) == 100


def test_stars_from_rating():
    assert stars_from_rating(90) == 4.5
    assert stars_from_rating(100) == 5.0


def test_edit_window_is_one_hour():
    submitted = datetime(2026, 11, 29, 23, 30, tzinfo=timezone.utc)
    assert can_edit(submitted, submitted + timedelta(minutes=59))
    assert can_edit(submitted, submitted + timedelta(hours=1))
    assert not can_edit(submitted, submitted + timedelta(minutes=61))


def test_deadline_is_next_monday_midnight():
    assert deadline_for(datetime(2026, 11, 23)) == datetime(2026, 11, 30)


def test_next_monday_in_nigeria():
    # Tuesday 17 Nov 2026 12:00 UTC -> Monday 23 Nov 00:00 WAT
    got = next_monday_wat(datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc))
    assert (got.year, got.month, got.day, got.hour) == (2026, 11, 23, 0)
    # on a Monday the next one is a week later
    assert next_monday_wat(datetime(2026, 11, 23, 9, 0, tzinfo=timezone.utc)).day == 30


def test_current_week():
    start = datetime(2026, 11, 23, tzinfo=timezone.utc)
    assert current_week(start, start - timedelta(days=1)) == 0
    assert current_week(start, start) == 1
    assert current_week(start, start + timedelta(days=7)) == 2
    assert current_week(start, start + timedelta(days=400)) == 13


def test_certificate_allows_two_missed_weeks():
    assert certificate_ok(11) and not certificate_ok(10)


def test_three_attempts_only():
    assert can_attempt(0) and can_attempt(2)
    assert not can_attempt(3)


def test_stars_ladder():
    assert stars_for_week(1) == 1
    assert stars_for_week(5) == 2
    assert stars_for_week(13) == 5
