from __future__ import annotations

import logging
import asyncio
from functools import lru_cache
from typing import Optional

from config.settings import get_settings

logger = logging.getLogger(__name__)


def get_postgres_pool():
    settings = get_settings()
    try:
        import asyncpg  # type: ignore
    except Exception:
        return None

    if not settings.database_url or not settings.database_url.startswith("postgres"):
        return None

    async def _create_pool():
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                return await asyncpg.create_pool(dsn=settings.database_url, command_timeout=10)
            except Exception as exc:
                if attempt >= max_retries:
                    logger.error("Postgres pool creation failed after retries: %s", exc)
                    raise
                await asyncio.sleep(0.5 * (2 ** (attempt - 1)))

    return _create_pool


@lru_cache(maxsize=1)
def get_redis_client():
    settings = get_settings()
    try:
        import redis  # type: ignore
    except Exception:
        return None

    if not settings.redis_url:
        return None

    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            client = redis.Redis.from_url(settings.redis_url)
            client.ping()
            return client
        except Exception as e:
            if attempt >= max_retries:
                logger.warning(f"Redis unavailable, falling back to memory: {e}")
                return None
            import time
            time.sleep(0.2 * (2 ** (attempt - 1)))


async def clear_redis_cache_global():
    """Clear all Redis cache across the entire application."""
    client = get_redis_client()
    if client:
        try:
            # Check if it has the attribute (it might be a mock or a different client type)
            if hasattr(client, "flushdb"):
                import asyncio
                # Support both sync and async flushdb (2026 industrial standard)
                if asyncio.iscoroutinefunction(client.flushdb):
                    await client.flushdb()
                else:
                    client.flushdb()
                logger.info("Global Redis cache cleared successfully")
        except Exception as e:
            logger.error(f"Failed to clear global Redis cache: {e}")


@lru_cache(maxsize=1)
def get_neo4j_driver():
    settings = get_settings()
    try:
        from neo4j import GraphDatabase  # type: ignore
    except Exception:
        return None

    if not settings.neo4j_uri or not settings.neo4j_user:
        return None

    try:
        return GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
    except Exception:
        return None


@lru_cache(maxsize=1)
def get_async_neo4j_driver():
    """Get async Neo4j driver for true async I/O (Neo4j 5.x+).
    
    Returns None if async driver not available or not configured.
    Prefer this over get_neo4j_driver() in async contexts for better performance.
    """
    settings = get_settings()
    try:
        from neo4j import AsyncGraphDatabase  # type: ignore
    except Exception:
        return None

    if not settings.neo4j_uri or not settings.neo4j_user:
        return None

    try:
        return AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
    except Exception:
        return None


@lru_cache(maxsize=1)
def get_chroma_client(persist_directory: Optional[str] = None):
    settings = get_settings()
    try:
        import chromadb  # type: ignore
        logger.info("chromadb imported successfully")
    except Exception as e:
        # If it's the specific Pydantic V2 "non-annotated attribute" error,
        # we still try to proceed or log it as a known environment conflict.
        err_msg = str(e)
        if "non-annotated attribute" in err_msg:
            logger.warning(
                f"chromadb import Warning (Pydantic V2 Conflict): {err_msg}"
            )
            # Note: The import might have actually partially succeeded or failed.
            # We return None to trigger MemoryVectorStore fallback.
        else:
            logger.error(f"chromadb import failed: {e}")
        return None

    persist_dir = persist_directory or settings.chroma_persist_directory
    logger.info(f"Chroma Persist Dir: {persist_dir}")
    try:
        # Graceful degradation for Environment incompatibilities (e.g. Python <-> Chroma)
        try:
            return chromadb.PersistentClient(path=persist_dir)
        except Exception as e:
            logger.error(f"Chroma client creation failed (Environment Issue): {e}")
            return None
    except Exception as e:
        logger.error(f"Chroma client creation failed: {e}")
        return None


def close_neo4j_driver() -> None:
    driver = get_neo4j_driver()
    if driver:
        try:
            driver.close()
        except Exception:
            pass
    get_neo4j_driver.cache_clear()


async def close_async_neo4j_driver() -> None:
    """Close async Neo4j driver and clear cache."""
    driver = get_async_neo4j_driver()
    if driver:
        try:
            await driver.close()
        except Exception:
            pass
    get_async_neo4j_driver.cache_clear()


def close_redis_client() -> None:
    client = get_redis_client()
    if client:
        try:
            client.close()
        except Exception:
            pass
    get_redis_client.cache_clear()
