"""Database session management with aggressive timeouts.

This module provides production-grade database session handling
with strict timeout controls to prevent hanging during outages.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.exc import OperationalError, TimeoutError as SATimeoutError

from backend.services.db import get_async_engine
from config.settings import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Get engine from existing db module (with timeouts already configured)
engine = get_async_engine()

# Session factory with explicit settings
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


@asynccontextmanager
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for FastAPI - provides database session with timeout handling.
    """
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database not configured"
        )
    
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_with_timeout(timeout_seconds: float = 6.0):
    """
    Context manager with explicit timeout for critical operations.
    """
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database not configured"
        )
    
    try:
        async with asyncio.timeout(timeout_seconds):
            async with AsyncSessionLocal() as session:
                yield session
                await session.commit()
    except asyncio.TimeoutError:
        logger.error(f"Database operation timed out after {timeout_seconds}s")
        raise HTTPException(
            status_code=503,
            detail="Database temporarily unavailable. Please retry."
        )
    except (OperationalError, SATimeoutError) as e:
        logger.error(f"Database error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )


# Health check function
async def check_database_health() -> bool:
    """
    Fast health check - should complete in <1s.
    """
    if engine is None:
        return False
    
    try:
        async with asyncio.timeout(2.0):
            async with AsyncSessionLocal() as session:
                from sqlalchemy import text
                result = await session.execute(text("SELECT 1"))
                return result.scalar() == 1
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        return False


# Alias for backward compatibility
get_async_session = get_db
