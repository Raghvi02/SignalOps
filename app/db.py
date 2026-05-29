"""Database setup: engine, session factory, declarative base.

We use the sync SQLAlchemy 2.0 API. It is simpler for a small project
and there is no measurable performance gap for our traffic.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Common parent class for all ORM models."""


engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def init_db() -> None:
    """Create all tables that do not yet exist. Idempotent."""
    from app import models  # noqa: F401  -- registers models on Base

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency. Hands out a session per request and closes it after."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
