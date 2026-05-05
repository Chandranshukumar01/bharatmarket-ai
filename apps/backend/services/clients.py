from __future__ import annotations

import logging

from backend.core.config.settings import get_settings
from backend.infrastructure.db_client import (
    PostgresPoolFactory,
)
from backend.infrastructure.db_client import (
    close_postgres_pool as _close_postgres_infra,
)
from backend.infrastructure.db_client import (
    get_postgres_pool as _get_postgres_infra,
)
from backend.infrastructure.neo4j_client import (
    Neo4jDriverFactory,
)
from backend.infrastructure.neo4j_client import (
    close_async_neo4j_driver as _close_async_neo4j_infra,
)
from backend.infrastructure.neo4j_client import (
    close_neo4j_driver as _close_neo4j_infra,
)
from backend.infrastructure.neo4j_client import (
    get_async_neo4j_driver as _get_async_neo4j_infra,
)
from backend.infrastructure.neo4j_client import (
    get_neo4j_driver as _get_neo4j_infra,
)

# 2026 FIX: Delegate to infrastructure layer instead of using DI container directly
# This breaks the DI God Object pattern by using explicit factories
from backend.infrastructure.redis_client import (
    RedisClientFactory,
)
from backend.infrastructure.redis_client import (
    close_redis_client as _close_redis_infra,
)
from backend.infrastructure.redis_client import (
    get_redis_client as _get_redis_infra,
)

logger = logging.getLogger(__name__)


# 2026: Re-export functions that delegate to infrastructure layer
# These maintain backward compatibility while breaking DI God Object pattern


def get_postgres_pool():
    """Get PostgreSQL connection pool (delegates to infrastructure)."""
    return _get_postgres_infra()


def get_redis_client():
    """Get Redis client (delegates to infrastructure)."""
    return _get_redis_infra()


def get_neo4j_driver():
    """Get Neo4j driver (delegates to infrastructure)."""
    return _get_neo4j_infra()


def get_async_neo4j_driver():
    """Get async Neo4j driver (delegates to infrastructure)."""
    return _get_async_neo4j_infra()


# Cleanup functions


def close_redis_client() -> None:
    """Close Redis client."""
    _close_redis_infra()


def close_neo4j_driver() -> None:
    """Close Neo4j driver."""
    _close_neo4j_infra()


async def close_async_neo4j_driver() -> None:
    """Close async Neo4j driver."""
    await _close_async_neo4j_infra()


def close_chroma_client() -> None:
    """Close ChromaDB client (no-op, placeholder for compatibility)."""
    pass


# 2026: Async cleanup for all clients
async def close_all_clients() -> None:
    """Close all external service clients."""
    logger.info("Closing all external service clients...")

    # Close async clients first
    try:
        await close_async_neo4j_driver()
    except Exception as e:
        logger.error(f"Error closing async Neo4j driver: {e}")

    try:
        await _close_postgres_infra()
    except Exception as e:
        logger.error(f"Error closing PostgreSQL pool: {e}")

    # Close sync clients
    close_neo4j_driver()
    close_redis_client()
    close_chroma_client()

    logger.info("All external service clients closed")


# Legacy compatibility functions


async def clear_redis_cache_global():
    """Clear all Redis cache across the entire application."""
    client = get_redis_client()
    if client:
        try:
            if hasattr(client, "flushdb"):
                import asyncio

                if asyncio.iscoroutinefunction(client.flushdb):
                    await client.flushdb()
                else:
                    client.flushdb()
                logger.info("Global Redis cache cleared successfully")
        except Exception as e:
            logger.error(f"Failed to clear global Redis cache: {e}")


# Factory reset for testing
def reset_all_factories():
    """Reset all client factories (useful for testing)."""
    RedisClientFactory.reset()
    PostgresPoolFactory.reset()
    Neo4jDriverFactory.reset()
    logger.info("All client factories reset")


# Backward compatibility for cache_clear pattern
def _make_cache_clear(key: str):
    def _clear():
        if key in ("redis_client",):
            RedisClientFactory.reset()
        elif key in ("neo4j_driver",):
            Neo4jDriverFactory.reset()
        elif key in ("chroma_client_default",):
            pass  # No-op for Chroma

    return _clear


get_redis_client.cache_clear = _make_cache_clear("redis_client")
get_neo4j_driver.cache_clear = _make_cache_clear("neo4j_driver")


# 2026: Deprecation warnings for old patterns
import warnings


def get_container_client(service_name: str):
    """
    DEPRECATED: Use explicit dependency injection instead.

    Old pattern: get_container().get("redis_client")
    New pattern: Inject client via constructor
    """
    warnings.warn(
        "get_container_client is deprecated. Use explicit dependency injection.",
        DeprecationWarning,
        stacklevel=2,
    )
    if service_name == "redis_client":
        return get_redis_client()
    elif service_name == "neo4j_driver":
        return get_neo4j_driver()
    elif service_name == "async_neo4j_driver":
        return get_async_neo4j_driver()
    return None


def get_chroma_client(persist_directory: str | None = None):
    """Get ChromaDB client (legacy, delegates to factory)."""
    settings = get_settings()
    try:
        import chromadb
    except ImportError:
        return None

    if not settings.chroma_persist_directory:
        return None

    try:
        return chromadb.PersistentClient(
            path=persist_directory or settings.chroma_persist_directory
        )
    except Exception:
        return None


get_chroma_client.cache_clear = lambda: None  # No-op for compatibility
