"""PostgreSQL SQLAlchemy engine, session factory, and health/migration helpers."""

from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all AccessLearn PostgreSQL ORM models."""


class DatabaseConnectionError(RuntimeError):
    """Raised when PostgreSQL is unconfigured or unreachable."""


_ENGINE_CACHE: dict[str, tuple[str, Engine, sessionmaker[Session]]] = {}


def _get_engine_and_factory() -> tuple[Engine, sessionmaker[Session]]:
    settings = get_settings()
    url = (settings.database_url or "").strip()
    if not url or "YOUR_POSTGRES_PASSWORD" in url:
        raise DatabaseConnectionError(
            "PostgreSQL DATABASE_URL is not configured in backend/.env. "
            "Set DATABASE_URL=postgresql+psycopg://<user>:<password>@127.0.0.1:5432/accesslearn "
            "or start PostgreSQL via docker-compose.yml."
        )

    cached = _ENGINE_CACHE.get("default")
    if cached and cached[0] == url:
        return cached[1], cached[2]

    if cached:
        try:
            cached[1].dispose()
        except Exception:
            pass

    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5} if url.startswith("postgresql") else {},
    )
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    _ENGINE_CACHE["default"] = (url, engine, factory)
    return engine, factory


def reset_engine_cache() -> None:
    """Dispose cached engine (useful in tests or after DATABASE_URL changes)."""
    cached = _ENGINE_CACHE.pop("default", None)
    if cached:
        try:
            cached[1].dispose()
        except Exception:
            pass


@contextmanager
def get_db_session() -> Iterator[Session]:
    """Yield a transactional SQLAlchemy session backed by PostgreSQL."""
    _, factory = _get_engine_and_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connection() -> tuple[bool, Optional[str]]:
    """Verify PostgreSQL connectivity using a lightweight SELECT 1 query."""
    try:
        engine, _ = _get_engine_and_factory()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except DatabaseConnectionError as exc:
        return False, str(exc)
    except Exception as exc:
        return False, f"PostgreSQL connection failed: {exc}"


def init_database_tables() -> None:
    """Create all PostgreSQL tables defined on Base.metadata if they do not exist."""
    from . import db_models  # noqa: F401 - ensures models register on Base.metadata

    engine, _ = _get_engine_and_factory()
    Base.metadata.create_all(bind=engine)
