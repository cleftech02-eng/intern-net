"""Development bootstrap: create tables, then seed reference data."""

from __future__ import annotations

import app.models  # noqa: F401  (registers all tables)
from app.core.config import settings
from app.database.base import Base
from app.database.connection import SessionLocal, engine
from app.database.seed import seed_demo_user, seed_reference_data
from app.database.seed_internship import seed_internship


def init_db() -> None:
    settings.assert_safe_database()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_reference_data(db)
        seed_internship(db)
        # Reference data is needed everywhere; the demo account is not.
        if settings.demo_seeding_enabled:
            seed_demo_user(db)


if __name__ == "__main__":
    init_db()
    print("Database initialised.")
