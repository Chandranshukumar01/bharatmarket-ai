"""Read/Write database routing for PostgreSQL read replicas."""

from __future__ import annotations

import os
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional

from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from sqlalchemy.pool import NullPool

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class DatabaseRoutingManager:
    def __init__(self):
        self.settings = get_settings()
        self._primary_engine: Optional[AsyncEngine] = None
        self._replica_engines: list[AsyncEngine] = []
        self._replica_index = 0

    def _normalize_url(self, url: str) -> str:
        url = (url or "").strip()
        if url.startswith("postgresql+asyncpg://"):
            return url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        return url

    def _create_engine(self, url: str, pool_size: int = 10, is_primary: bool = True) -> AsyncEngine:
        """Create async engine with optimized settings."""
        connect_args = {"timeout": 5}
        if url.startswith("postgresql"):
            connect_args["command_timeout"] = 5

        kwargs = {
            "pool_pre_ping": True,
            "connect_args": connect_args,
            "pool_size": pool_size,
            "pool_timeout": 30,
            "pool_recycle": 300,
        }

        test_mode = os.environ.get("TEST_MODE") == "true"
        if test_mode:
            # Use NullPool in tests; keep pool_size in kwargs so tests can assert on it
            kwargs["poolclass"] = NullPool
        else:
            kwargs["max_overflow"] = 5 if is_primary else 10
            kwargs["pool_use_lifo"] = True

        return create_async_engine(url, **kwargs)

    async def initialize(self):
        primary_url = self._normalize_url(self.settings.database_url)
        if primary_url:
            self._primary_engine = self._create_engine(primary_url, pool_size=15, is_primary=True)
            logger.info("Primary database engine initialized")

        replica_urls = getattr(self.settings, 'database_replica_urls', [])
        if not replica_urls and primary_url:
            replica_urls = [primary_url]

        for i, replica_url in enumerate(replica_urls):
            url = self._normalize_url(replica_url)
            engine = self._create_engine(url, pool_size=10, is_primary=False)
            self._replica_engines.append(engine)
            logger.info(f"Replica {i+1} engine initialized")

        if not self._replica_engines and primary_url:
            self._replica_engines = [self._primary_engine]

    def get_primary(self) -> AsyncEngine:
        if not self._primary_engine:
            raise RuntimeError("Primary database not initialized")
        return self._primary_engine

    def get_replica(self) -> AsyncEngine:
        if not self._replica_engines:
            raise RuntimeError("No replica databases available")
        engine = self._replica_engines[self._replica_index]
        self._replica_index = (self._replica_index + 1) % len(self._replica_engines)
        return engine

    async def close(self):
        if self._primary_engine:
            await self._primary_engine.dispose()
        for engine in self._replica_engines:
            if engine != self._primary_engine:
                await engine.dispose()
        logger.info("All database engines closed")


_routing_manager: Optional[DatabaseRoutingManager] = None


async def get_routing_manager() -> DatabaseRoutingManager:
    global _routing_manager
    if _routing_manager is None:
        _routing_manager = DatabaseRoutingManager()
        await _routing_manager.initialize()
    return _routing_manager


async def close_routing_manager():
    global _routing_manager
    if _routing_manager:
        await _routing_manager.close()
        _routing_manager = None


def get_primary_engine() -> AsyncEngine:
    if not _routing_manager:
        raise RuntimeError("Routing manager not initialized")
    return _routing_manager.get_primary()


def get_replica_engine() -> AsyncEngine:
    if not _routing_manager:
        raise RuntimeError("Routing manager not initialized")
    return _routing_manager.get_replica()
