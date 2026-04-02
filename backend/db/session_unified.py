"""Unified database session management for BharatMarket AI.

2026 Industry Standard: Exactly ONE way to access database session.
- Unified configuration (expire_on_commit=False, autoflush=False)
- Guaranteed commit/rollback behavior
- Observability integration
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.services.db import get_async_engine
from backend.observability import log_db_query, get_request_id


# 2026 Industry Standard Session Configuration
# - expire_on_commit=False: Required for async (prevents lazy loading issues)
# - autoflush=False: Explicit control over flush timing
# - autocommit=False: Never auto-commit
UnifiedSessionLocal: Optional[async_sessionmaker] = None


def _get_session_factory() -> async_sessionmaker:
    """Get or create the unified session factory."""
    global UnifiedSessionLocal
    
    if UnifiedSessionLocal is not None:
        return UnifiedSessionLocal
    
    engine = get_async_engine()
    if engine is None:
        raise RuntimeError("Database engine not configured")
    
    UnifiedSessionLocal = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,    # Required for async
        autoflush=False,           # Explicit flush control
        autocommit=False,          # Never auto-commit
    )
    
    return UnifiedSessionLocal


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    THE ONLY WAY to get a database session in BharatMarket AI.
    
    Industry 2026 Golden Rule:
    - There must be exactly ONE way to access DB session
    - All code must use this function
    - Never create sessions directly
    
    Usage:
        async with get_db_session() as session:
            # Automatic commit on success
            # Automatic rollback on exception
            result = await session.execute(...)
    
    Raises:
        HTTPException: If database is not configured
    """
    try:
        factory = _get_session_factory()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Database not configured")
    
    session: Optional[AsyncSession] = None
    committed = False
    
    try:
        async with factory() as session:
            yield session
            await session.commit()
            committed = True
    except Exception:
        if session is not None:
            await session.rollback()
        raise
    finally:
        if session is not None and not committed:
            # Safety net: ensure rollback on any uncaught exit
            try:
                await session.rollback()
            except Exception:
                pass


@asynccontextmanager
async def get_db_session_with_timeout(timeout_seconds: float = 6.0) -> AsyncGenerator[AsyncSession, None]:
    """
    Session with explicit timeout for critical operations.
    
    Uses asyncio.timeout() for strict timeout enforcement.
    
    Args:
        timeout_seconds: Maximum time allowed for operation
        
    Raises:
        HTTPException: If database not configured or operation times out
    """
    import asyncio
    
    try:
        factory = _get_session_factory()
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Database not configured")
    
    try:
        async with asyncio.timeout(timeout_seconds):
            async with factory() as session:
                yield session
                await session.commit()
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=503,
            detail=f"Database operation timed out after {timeout_seconds}s"
        )


# Deprecated: For backward compatibility only
@asynccontextmanager
async def get_async_session() -> AsyncGenerator[Optional[AsyncSession], None]:
    """
    DEPRECATED: Use get_db_session() instead.
    
    This function exists only for backward compatibility.
    All new code should use get_db_session().
    """
    import warnings
    warnings.warn(
        "get_async_session() is deprecated. Use get_db_session() from backend.db.session_unified",
        DeprecationWarning,
        stacklevel=2
    )
    
    try:
        async with get_db_session() as session:
            yield session
    except HTTPException:
        yield None
