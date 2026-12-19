"""Database engine / session management.

Targets PostgreSQL (per spec) and transparently falls back to a local SQLite
file when DATABASE_URL is not configured, so the app runs with zero setup.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

log = logging.getLogger(__name__)

connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
engine_kwargs: dict = {"pool_pre_ping": True, "future": True}
if not settings.is_sqlite:
    engine_kwargs.update(pool_size=10, max_overflow=20)

engine = create_engine(settings.database_url, connect_args=connect_args, **engine_kwargs)

if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (registers mappers)

    Base.metadata.create_all(bind=engine)
    log.info("Database ready at %s", settings.database_url.split("@")[-1])
