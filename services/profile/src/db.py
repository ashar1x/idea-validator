"""Database engine, session factory, and health check for M2."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from services.profile.src.orm import Base

DEFAULT_SQLITE_PATH = Path(os.getenv("PROFILE_DB_PATH", "/tmp/idea_validator_profile.db"))


def resolve_database_url(database_url: str | None = None) -> str:
    url = database_url or os.getenv("DATABASE_URL", "")
    if url:
        return url
    pg_host = os.getenv("POSTGRES_HOST", "").strip()
    if pg_host:
        user = os.getenv("POSTGRES_USER", "agentops")
        pwd = os.getenv("POSTGRES_PASSWORD", "change-me")
        db = os.getenv("POSTGRES_DB", "agentops")
        port = os.getenv("POSTGRES_PORT", "5432")
        return f"postgresql://{user}:{pwd}@{pg_host}:{port}/{db}"
    return f"sqlite:///{DEFAULT_SQLITE_PATH}"


class DatabaseManager:
    """Manages SQLAlchemy engine/session lifecycle without module-level side effects."""

    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = resolve_database_url(database_url)
        connect_args = {"check_same_thread": False} if self.database_url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(
            self.database_url, future=True, pool_pre_ping=True, connect_args=connect_args
        )
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False
        )

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        db = self.session_factory()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def is_reachable(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def dispose(self) -> None:
        self.engine.dispose()
