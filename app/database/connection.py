"""Database engine/session with pooling. Spec §8.

The engine is created lazily so importing this module never requires the DB driver to be
installed or a connection string to be reachable — only the first get_session()/get_engine()
call does. Keeps `import app.*` clean in environments without psycopg (CI import-checks, docs builds).
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url, pool_pre_ping=True, pool_size=5, max_overflow=10, future=True
    )


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), expire_on_commit=False, class_=Session)


def SessionLocal() -> Session:
    return _session_factory()()


@contextmanager
def get_session():
    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
