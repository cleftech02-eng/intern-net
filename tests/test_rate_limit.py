"""The rate limiter stores its counters in the database, not in process memory."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.exceptions import APIError
from app.core.rate_limit import enforce
from app.database.connection import SessionLocal
from app.models import RateLimitCounter


def test_each_hit_is_stored_in_the_database():
    enforce("unit-db:1", max_requests=5)
    with SessionLocal() as db:
        rows = db.query(RateLimitCounter).all()
        assert len(rows) == 1
        assert rows[0].key == "unit-db:1"
        assert rows[0].hits == 1


def test_the_limit_applies_after_a_new_process_would_have_started():
    # No in-memory state exists; a second call proves the count is persisted.
    enforce("unit-persist:1", max_requests=2)
    enforce("unit-persist:1", max_requests=2)
    with pytest.raises(APIError) as error:
        enforce("unit-persist:1", max_requests=2)
    assert error.value.status_code == 429
    assert error.value.code == "rate_limited"

    with SessionLocal() as db:
        row = db.query(RateLimitCounter).filter(RateLimitCounter.key == "unit-persist:1").one()
        assert row.hits == 3


def test_keys_do_not_share_a_counter():
    enforce("unit-key-a:1", max_requests=1)
    enforce("unit-key-b:1", max_requests=1)  # would raise if the keys shared a row


def test_concurrent_hits_are_counted_exactly_once_each():
    workers = 8

    def hit(_):
        enforce("unit-concurrent", max_requests=1000)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(hit, range(workers)))

    with SessionLocal() as db:
        row = db.query(RateLimitCounter).filter(RateLimitCounter.key == "unit-concurrent").one()
        assert row.hits == workers


def test_login_endpoint_returns_429_after_the_limit(client):
    payload = {"email": "rate-limit-target@example.com", "password": "wrong-password"}
    for _ in range(12):
        client.post("/api/v1/auth/login", json=payload)

    blocked = client.post("/api/v1/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
