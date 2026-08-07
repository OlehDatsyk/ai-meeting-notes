"""
database.py
------------
SQLAlchemy engine, session factory and Base declarative class for
the AI Meeting Notes application. Uses SQLite by default (file-based,
zero-config) which is perfect for small/medium deployments on
Render/Railway. The DATABASE_URL can be overridden via environment
variable to point at Postgres/MySQL etc. without any code changes.
"""

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SQLITE_PATH = os.path.join(BASE_DIR, "meeting_notes.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH}")

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    # Needed for SQLite to allow usage across FastAPI's threaded requests.
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def init_db() -> None:
    """Create all database tables if they do not already exist."""
    import models  # noqa: F401  (ensures models are registered on Base)

    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency that yields a database session per-request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context():
    """Context manager version of get_db for use outside of FastAPI routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
