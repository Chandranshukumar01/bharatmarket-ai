"""
PostgreSQL client infrastructure — Delegates to SQLAlchemy async engine.

2026 CRITICAL FIX: Previously created a SECOND asyncpg.create_pool() alongside
the SQLAlchemy async engine pool. This caused dual connection allocation:
  - SQLAlchemy pool: pool_size=10, max_overflow=5 = 15 connections
  - asyncpg direct:  min_size=20, max_size=40 = 40 connections
  - Total per worker: up to 55 connections
  - With HPA 20 pods: 20 × 55 = 1,100 vs PostgreSQL max_connections=150

FIX: Eliminated the raw asyncpg pool entirely. Now delegates to SQLAlchemy's
async engine which already manages connection pooling properly. For raw SQL
operations, uses the engine's connection directly.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Type alias maintained for backward compatibility
PostgresPool = Any


class PostgresPoolFactory:
    """Factory that delegates to SQLAlchemy async engine.
    
    2026 FIX: No longer creates a separate asyncpg pool.
    Uses SQLAlchemy's managed connection pool instead.
    """

    _engine: Optional[Any] = None

    @classmethod
    def _get_engine(cls):
        """Get SQLAlchemy async engine (lazy, singleton)."""
        if cls._engine is None:
            from backend.core.db import get_async_engine
            cls._engine = get_async_engine()
        return cls._engine

    @classmethod
    async def create(cls) -> Optional[Any]:
        """Return the SQLAlchemy engine (backward compatible interface)."""
        return cls._get_engine()

    @classmethod
    async def get(cls) -> Optional[Any]:
        """Get existing engine."""
        return cls._get_engine()

    @classmethod
    async def close(cls) -> None:
        """Close engine connection pool."""
        if cls._engine:
            try:
                await cls._engine.dispose()
                cls._engine = None
                logger.info("PostgreSQL engine disposed")
            except Exception as e:
                logger.error(f"Error disposing PostgreSQL engine: {e}")

    @classmethod
    def reset(cls) -> None:
        """Reset factory state (for testing)."""
        cls._engine = None


class _EnginePoolProxy:
    """Proxy that makes SQLAlchemy engine behave like asyncpg pool.
    
    Provides acquire() context manager for backward compatibility
    with code that expected asyncpg.Pool.acquire().
    """
    
    def __init__(self, engine):
        self._engine = engine
    
    def acquire(self):
        """Acquire a connection (delegates to engine.connect()).
        
        Returns an async context manager for compatibility with 
        asyncwith pool.acquire() as conn: pattern.
        """
        return self._engine.connect()
    
    async def close(self):
        """Dispose the engine."""
        await self._engine.dispose()


async def get_postgres_pool() -> Optional[Any]:
    """Get PostgreSQL pool instance.
    
    2026 FIX: Returns a proxy around the SQLAlchemy engine pool
    instead of a separate asyncpg pool. This eliminates dual 
    connection allocation that could exhaust PostgreSQL max_connections.
    """
    engine = await PostgresPoolFactory.get()
    if engine is None:
        return None
    return _EnginePoolProxy(engine)


async def close_postgres_pool() -> None:
    """Close PostgreSQL pool."""
    await PostgresPoolFactory.close()
