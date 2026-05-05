"""App-scoped session factory - ZERO GLOBALS.

2026 FINAL ARCHITECTURE: No module-level state. Engine injected via request.app.state.
This eliminates the import-time side effects and global singletons that caused
the test isolation failures.

Rule: Export ONLY factories, never stateful objects.
"""

from fastapi import Request
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from contextlib import asynccontextmanager


@asynccontextmanager
async def get_db_session(request: Request):
    """Get session bound to request's app engine.

    Industry 2026 Golden Rule:
    - Engine comes from request.app.state (explicit injection)
    - Session factory created fresh each call (no global caching)
    - Short-lived session with automatic commit/rollback

    Usage:
        @router.post("/endpoint")
        async def endpoint(request: Request):
            async with get_db_session(request) as session:
                # Use session...
                pass

    Args:
        request: FastAPI request object with app.state.engine

    Yields:
        AsyncSession bound to the app's engine

    Raises:
        RuntimeError: If request.app.state.engine is not set
    """
    # Get engine from app state (injected at startup)
    engine = request.app.state.engine

    if engine is None:
        raise RuntimeError("Database engine not configured in app.state")

    # Create session factory bound to THIS engine instance
    # NOTE: This is created fresh each call - no global caching
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,  # Required for async
        autoflush=False,  # Explicit flush control
        autocommit=False,  # Never auto-commit
    )

    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def create_engine_from_settings(settings):
    """Create async engine from settings (used in app lifespan).

    This is the ONLY place where engine creation happens.
    No module-level engine singletons.

    Args:
        settings: Application settings with database_url

    Returns:
        AsyncEngine configured for the application
    """
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    url = _normalize_database_url(settings.database_url)

    # SQLite-specific args vs PostgreSQL args
    connect_args = {"timeout": 5}
    if url.startswith("postgresql"):
        connect_args["command_timeout"] = 5

    kwargs = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
        "echo": True,  # Phase 3 metric tracking
    }

    # Test mode: Use NullPool to prevent pool exhaustion
    if settings.environment == "test":
        kwargs["poolclass"] = NullPool
    elif not url.startswith("sqlite"):
        # Production PostgreSQL pool settings
        # 2026 FIX: Previous pool_size=5, max_overflow=0 caused pool exhaustion
        # under any concurrent load (zero burst capacity).
        # Formula: (pool_size + max_overflow) × workers ≤ pg max_connections
        kwargs.update(
            {
                "pool_size": 10,         # Base persistent connections per worker
                "max_overflow": 10,      # Burst capacity (was 0 — no bursts allowed)
                "pool_timeout": 5,       # Fail fast, don't silently queue
                "pool_recycle": 1800,    # Recycle connections every 30min
                "pool_use_lifo": True,   # Reuse hot connections first
            }
        )

    return create_async_engine(url, **kwargs)


def _normalize_database_url(url: str) -> str:
    """Normalize database URL for async drivers."""
    url = (url or "").strip()

    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)

    return url
