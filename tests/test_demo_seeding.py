"""Demo seeding is a development tool and must never run in production."""

from __future__ import annotations

from app.core.config import settings
from app.database.connection import SessionLocal
from app.database.init_db import init_db
from app.database.seed import seed_demo_user
from app.models import User

DEMO_EMAIL = "demo@internnet.dev"


def demo_user_count() -> int:
    with SessionLocal() as db:
        return db.query(User).filter(User.email == DEMO_EMAIL).count()


def test_demo_seeding_is_off_by_default(monkeypatch):
    monkeypatch.setattr(settings, "seed_demo_data", False)
    monkeypatch.setattr(settings, "environment", "development")
    assert settings.demo_seeding_enabled is False

    init_db()
    assert demo_user_count() == 0


def test_startup_skips_demo_seeding_in_production(client, monkeypatch):
    monkeypatch.setattr(settings, "seed_demo_data", True)
    monkeypatch.setattr(settings, "environment", "production")

    assert settings.demo_seeding_enabled is False
    init_db()
    assert demo_user_count() == 0


def test_the_seed_function_itself_refuses_production(monkeypatch):
    monkeypatch.setattr(settings, "seed_demo_data", True)
    monkeypatch.setattr(settings, "environment", "production")

    with SessionLocal() as db:
        seed_demo_user(db)
    assert demo_user_count() == 0


def test_development_can_still_create_the_demo_account_explicitly(monkeypatch):
    monkeypatch.setattr(settings, "seed_demo_data", True)
    monkeypatch.setattr(settings, "environment", "development")
    assert settings.demo_seeding_enabled is True

    with SessionLocal() as db:
        seed_demo_user(db)

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == DEMO_EMAIL).one()
        assert user.email_verified is True
        assert user.password_hash
        assert "InternNet123" not in user.password_hash
