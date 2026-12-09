"""SQLAlchemy engine and session management.

The same engine configuration serves local PostgreSQL and the Supabase-hosted
database; only ``DATABASE_URL`` differs. SQLite stays available for the test
suite through ``TEST_DATABASE_URL``.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_url = settings.sqlalchemy_database_url

if settings.is_sqlite:
    engine = create_engine(
        _url,
        # timeout: wait for a write lock instead of failing at once. The rate
        # limiter and the seed step can write from more than one thread.
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,
        future=True,
    )
else:
    _connect_args: dict = {}
    if settings.database_requires_ssl:
        # pg8000 takes an ssl.SSLContext (True enables its default context);
        # a libpq-based driver would take sslmode=require instead.
        if "+pg8000" in _url:
            _connect_args = {"ssl_context": True}
        else:
            _connect_args = {"sslmode": "require"}
    engine = create_engine(
        _url,
        connect_args=_connect_args,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800,
        future=True,
    )

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a request-scoped session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
