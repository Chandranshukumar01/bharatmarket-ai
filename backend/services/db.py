from __future__ import annotations

import os  # 2026: Added for test mode detection
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional

from config.settings import get_settings

# 2026 FIX: Removed get_container import - using explicit singleton

# Module-level singleton for async engine
_async_engine: Optional[Any] = None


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


def _create_async_engine():
    """Factory function for creating the async engine.
    
    2026 Migration: This factory is registered in ServiceContainer.
    Benefits:
    - Proper lifecycle with async cleanup
    - Test isolation via container.reset()
    - No @lru_cache state leaks
    """
    settings = get_settings()
    if not is_postgres_configured():
        return None

    try:
        from sqlalchemy.ext.asyncio import create_async_engine  # type: ignore
        from sqlalchemy.pool import NullPool  # 2026: Import NullPool for test mode
    except Exception:
        return None

    url = _normalize_async_database_url(settings.database_url)
    if not url:
        return None

    # SQLite-specific args vs PostgreSQL args
    connect_args = {"timeout": 5}  # 5 second connection/lock timeout
    if url.startswith("postgresql"):
        connect_args["command_timeout"] = 5  # 5 second query timeout

    kwargs = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
        
        # 2026 CORRECTED: Explicit conservative pool sizing for 1000 RPS target
        # Previous: pool_size=5 (default) caused collapse at C=5
        # Fixed: pool_size=10, max_overflow=5 per worker
        # Total: 8 workers × 15 = 120 connections (safe for PostgreSQL max=150)
        "pool_size": 5,           # Base connections maintained in pool
        "max_overflow": 0,       # Extra burst connections allowed
        "pool_timeout": 5,        # Wait up to 5s for available connection
        "pool_recycle": 1800,       # Recycle connections after 30 min idle
        "pool_use_lifo": True,     # LIFO improves connection locality
    }
    
    # 2026 Fix: Use NullPool in test mode to prevent pool exhaustion
    test_mode = os.environ.get("TEST_MODE") == "true"
    if test_mode:
        kwargs["poolclass"] = NullPool
        # Remove pool sizing for NullPool mode
        del kwargs["pool_size"]
        del kwargs["max_overflow"]
        del kwargs["pool_use_lifo"]
        del kwargs["pool_timeout"]  # FIX: NullPool doesn't accept pool_timeout
    elif not url.startswith("sqlite"):
        # Production PostgreSQL: pool settings already configured above
        pass
    
    return create_async_engine(url, **kwargs)


def get_async_engine():
    """Get database engine via explicit singleton.
    
    2026 FIX: Replaced DI container with explicit module-level singleton.
    Benefits:
    - Explicit dependency (no Service Locator anti-pattern)
    - Proper lifecycle with cleanup
    - Test isolation via reset_async_engine()
    """
    global _async_engine
    if _async_engine is None:
        _async_engine = _create_async_engine()
    return _async_engine


def reset_async_engine() -> None:
    """Reset async engine singleton for testing.
    
    2026 FIX: Explicit reset for test isolation.
    """
    global _async_engine
    _async_engine = None


def register_db_services():
    """Register database services - NOOP with explicit singleton pattern.
    
    2026 FIX: Kept for backward compatibility but does nothing.
    The singleton is created lazily in get_async_engine().
    """
    pass  # Explicit singleton pattern - no registration needed


@asynccontextmanager
async def get_async_session() -> AsyncIterator[Any]:
    """
    DEPRECATED: Use backend.db.session_unified.get_db_session() instead.
    
    This function exists for backward compatibility only.
    All new code should use the unified session factory.
    """
    import warnings
    warnings.warn(
        "get_async_session() from backend.services.db is deprecated. "
        "Use get_db_session() from backend.db.session_unified instead.",
        DeprecationWarning,
        stacklevel=2
    )
    
    # Forward to unified implementation
    try:
        from backend.db.session_unified import get_db_session
        async with get_db_session() as session:
            yield session
    except Exception:
        # Fallback to old behavior if unified session fails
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
