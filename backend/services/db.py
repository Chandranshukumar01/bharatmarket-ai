from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from config.settings import get_settings


def _normalize_async_database_url(database_url: str) -> str:
    url = (database_url or "").strip()
    if not url:
        return ""
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)
    return url


def is_postgres_configured() -> bool:
    """Checks if a valid database (Postgres or SQLite) is configured."""
    settings = get_settings()
    url = (settings.database_url or "").strip().lower()
    return url.startswith("postgres") or url.startswith("sqlite")


def get_async_engine():
    settings = get_settings()
    if not is_postgres_configured():
        return None

    try:
        from sqlalchemy.ext.asyncio import create_async_engine  # type: ignore
    except Exception:
        return None

    url = _normalize_async_database_url(settings.database_url)
    if not url:
        return None

    # SQLite-specific args
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        # PostgreSQL: add connection timeout to prevent hangs
        connect_args = {"timeout": 5}  # 5 second connection timeout

    return create_async_engine(
        url, 
        pool_pre_ping=True, 
        connect_args={
            "timeout": 5,  # 5 second connection timeout
            "command_timeout": 5,  # 5 second query timeout
        },
        pool_timeout=5,  # Wait up to 5s for a connection from pool
        pool_recycle=300,  # Recycle connections after 5 minutes
    )


@asynccontextmanager
async def get_async_session() -> AsyncIterator[Any]:
    engine = get_async_engine()
    if engine is None:
        yield None
        return

    try:
        from sqlalchemy.ext.asyncio import async_sessionmaker  # type: ignore
    except Exception:
        yield None
        return

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
