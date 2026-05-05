from __future__ import annotations

import math
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from backend.core.config.settings import get_settings

_async_engine: Any | None = None


def _register_sqlite_functions(sync_engine_or_conn):
    """Register custom SQLite functions.

    MUST be called with engine.sync_engine (not AsyncEngine) to avoid
    NotImplementedError on synchronous event listeners.
    """
    import sqlite3

    from sqlalchemy import event

    def stddev_func(values):
        if not values or len(values) < 2:
            return 0.0
        n = len(values)
        mean = sum(values) / n
        variance = sum((x - mean) ** 2 for x in values) / n
        return math.sqrt(variance)

    @event.listens_for(sync_engine_or_conn, "connect")
    def on_connect(dbapi_conn, connection_record):
        if isinstance(dbapi_conn, sqlite3.Connection):
            dbapi_conn.create_function(
                "stddev",
                1,
                lambda x: stddev_func([x]) if isinstance(x, (int, float)) else 0.0,
            )

            class StdDevAggregate:
                def __init__(self):
                    self.values = []

                def step(self, value):
                    if value is not None:
                        self.values.append(value)

                def finalize(self):
                    return stddev_func(self.values)

            dbapi_conn.create_aggregate("stddev", 1, StdDevAggregate)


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
    settings = get_settings()
    url = (settings.database_url or "").strip().lower()
    return url.startswith("postgres") or url.startswith("sqlite")


def _create_async_engine():
    settings = get_settings()
    if not is_postgres_configured():
        return None

    try:
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy.pool import NullPool
    except Exception:
        return None

    url = _normalize_async_database_url(settings.database_url)
    if not url:
        return None

    connect_args = {"timeout": 5}
    if url.startswith("postgresql"):
        connect_args["command_timeout"] = 5

    kwargs = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
        "pool_size": 10,
        "max_overflow": 10,
        "pool_timeout": 5,
        "pool_recycle": 1800,
        "pool_use_lifo": True,
    }

    test_mode = os.environ.get("TEST_MODE") == "true"
    if test_mode:
        kwargs["poolclass"] = NullPool
        for k in ("pool_size", "max_overflow", "pool_use_lifo", "pool_timeout"):
            kwargs.pop(k, None)

    engine = create_async_engine(url, **kwargs)

    # Register SQLite functions for compatibility
    if url.startswith("sqlite"):
        _register_sqlite_functions(engine.sync_engine)

    return engine


def get_async_engine():
    global _async_engine
    if _async_engine is None:
        _async_engine = _create_async_engine()
    return _async_engine


def reset_async_engine() -> None:
    global _async_engine
    _async_engine = None


def register_db_services():
    pass  # Explicit singleton — no registration needed


@asynccontextmanager
async def get_async_session() -> AsyncIterator[Any]:
    import warnings

    warnings.warn(
        "get_async_session() from backend.core.db.engine is deprecated. "
        "Use get_db_session() from backend.core.db instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    try:
        from backend.core.db.session import get_db_session

        async with get_db_session() as session:
            yield session
    except Exception:
        engine = get_async_engine()
        if engine is None:
            yield None
            return
        try:
            from sqlalchemy.ext.asyncio import async_sessionmaker
        except Exception:
            yield None
            return
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            yield session
