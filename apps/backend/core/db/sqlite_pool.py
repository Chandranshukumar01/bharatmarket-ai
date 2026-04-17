"""
aiosqlitepool Integration Module - 2026 Best Practices

This module provides native async SQLite connection pooling for the L3 cache,
eliminating the need for asyncio.to_thread() wrappers.

Usage:
    from backend.core.db.sqlite_pool import get_db_connection
    
    async with get_db_connection() as conn:
        cursor = await conn.execute("SELECT * FROM cache WHERE key = ?", (key,))
        row = await cursor.fetchone()
"""

import os
from typing import Optional, AsyncGenerator
from pathlib import Path

# Optional import - gracefully degrade if aiosqlitepool not installed
try:
    import aiosqlite
    from aiosqlitepool import SQLiteConnectionPool
    AIOSQLITE_AVAILABLE = True
except ImportError:
    AIOSQLITE_AVAILABLE = False
    aiosqlite = None
    SQLiteConnectionPool = None

from backend.config.logging_config import get_logger

logger = get_logger(__name__)

# Global pool instance
_sqlite_pool: Optional[SQLiteConnectionPool] = None

# 2026 Production PRAGMA configuration
SQLITE_PRAGMAS = [
    ("PRAGMA journal_mode", "WAL"),           # Write-Ahead Logging for concurrent reads
    ("PRAGMA synchronous", "NORMAL"),         # Balance safety/performance
    ("PRAGMA cache_size", "10000"),          # 10MB page cache
    ("PRAGMA temp_store", "MEMORY"),         # Temp tables in RAM
    ("PRAGMA mmap_size", "268435456"),       # 256MB memory-mapped I/O
    ("PRAGMA foreign_keys", "ON"),           # Data integrity
    ("PRAGMA busy_timeout", "5000"),         # Wait up to 5s for locks
]


async def create_sqlite_connection() -> "aiosqlite.Connection":
    """
    Factory for creating optimized SQLite connections.
    Called by the pool whenever a new connection is needed.
    """
    # Default to project cache directory
    base_dir = Path(__file__).parent.parent.parent
    cache_dir = base_dir / "cache"
    cache_dir.mkdir(exist_ok=True)
    db_path = str(cache_dir / "l3_cache.db")
    
    conn = await aiosqlite.connect(db_path)
    
    # Apply 2026 production PRAGMAs
    for pragma_name, value in SQLITE_PRAGMAS:
        try:
            await conn.execute(f"{pragma_name} = {value}")
        except Exception as e:
            logger.warning(f"Failed to set {pragma_name}: {e}")
    
    # Enable foreign keys
    await conn.execute("PRAGMA foreign_keys = ON")
    
    logger.debug(f"Created new SQLite connection with PRAGMAs: {db_path}")
    return conn


# Pool configuration optimized for read-heavy cache workloads
POOL_CONFIG = {
    "pool_size": 20,              # High for read-heavy cache ops
    "acquisition_timeout": 15,    # Fail fast if pool exhausted
    "idle_timeout": 3600,         # Recycle connections hourly
}


async def init_pool() -> Optional[SQLiteConnectionPool]:
    """
    Initialize the SQLite connection pool.
    Called during FastAPI lifespan startup.
    """
    global _sqlite_pool
    
    if not AIOSQLITE_AVAILABLE:
        logger.warning("aiosqlitepool not available, using thread fallback")
        return None
    
    if _sqlite_pool is not None:
        logger.debug("SQLite pool already initialized")
        return _sqlite_pool
    
    try:
        _sqlite_pool = SQLiteConnectionPool(
            connection_factory=create_sqlite_connection,
            **POOL_CONFIG
        )
        # 2026 FIX: aiosqlitepool 1.0.0 does not have an .initialize() method.
        # It initializes lazily upon first connection request.
        logger.info(f"SQLite connection pool initialized (lazy): {POOL_CONFIG}")
        return _sqlite_pool
    except Exception as e:
        logger.error(f"Failed to initialize SQLite pool: {e}")
        return None


async def close_pool() -> None:
    """
    Close the SQLite connection pool gracefully.
    Called during FastAPI lifespan shutdown.
    """
    global _sqlite_pool
    
    if _sqlite_pool is not None:
        try:
            await _sqlite_pool.close()
            logger.info("SQLite connection pool closed")
        except Exception as e:
            logger.warning(f"Error closing SQLite pool: {e}")
        finally:
            _sqlite_pool = None


async def get_db_connection() -> AsyncGenerator["aiosqlite.Connection", None]:
    """
    Context manager for getting a connection from the pool.
    
    Usage:
        async with get_db_connection() as conn:
            cursor = await conn.execute("SELECT * FROM cache")
            rows = await cursor.fetchall()
    """
    global _sqlite_pool
    
    if not AIOSQLITE_AVAILABLE or _sqlite_pool is None:
        raise RuntimeError(
            "aiosqlitepool not available. "
            "Install with: pip install aiosqlite aiosqlitepool"
        )
    
    async with _sqlite_pool.connection() as conn:
        yield conn


def is_native_async_available() -> bool:
    """Check if native async SQLite is available."""
    return AIOSQLITE_AVAILABLE and _sqlite_pool is not None


# Backward compatibility: export the pool for direct access
__all__ = [
    "init_pool",
    "close_pool", 
    "get_db_connection",
    "is_native_async_available",
    "SQLITE_PRAGMAS",
    "POOL_CONFIG",
]
