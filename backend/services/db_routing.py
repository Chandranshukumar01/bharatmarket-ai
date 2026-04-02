"""Read/Write database routing for PostgreSQL read replicas.

2026 Industrial Grade: Phase 3 - 10k RPS Scaling
Separates read and write traffic to primary/replica databases.
"""

from __future__ import annotations

import os
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional

from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from sqlalchemy.pool import NullPool

from config.settings import get_settings

# 2026 FIX: Removed unused get_container import - using explicit singleton pattern

logger = logging.getLogger(__name__)


class DatabaseRoutingManager:
    """Manages primary (write) and replica (read) database connections.
    
    Architecture:
    - Primary: All writes + transactional reads
    - Replicas: Read-only queries (SELECT without transaction)
    
    2026 Best Practice: Use 1 primary + 3 replicas for 10k RPS
    """
    
    def __init__(self):
        self.settings = get_settings()
        self._primary_engine: Optional[AsyncEngine] = None
        self._replica_engines: list[AsyncEngine] = []
        self._replica_index = 0  # Round-robin counter
    
    def _normalize_url(self, url: str) -> str:
        """Convert to asyncpg URL format."""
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
            "max_overflow": 5 if is_primary else 10,  # More overflow for replicas
            "pool_timeout": 30,
            "pool_recycle": 300,
            "pool_use_lifo": True,
        }
        
        # Test mode: use NullPool
        test_mode = os.environ.get("TEST_MODE") == "true"
        if test_mode:
            kwargs["poolclass"] = NullPool
            del kwargs["pool_size"]
            del kwargs["max_overflow"]
            del kwargs["pool_use_lifo"]
        
        return create_async_engine(url, **kwargs)
    
    async def initialize(self):
        """Initialize primary and replica engines."""
        
        # Primary (writes)
        primary_url = self._normalize_url(self.settings.database_url)
        if primary_url:
            self._primary_engine = self._create_engine(
                primary_url, 
                pool_size=15,  # More connections for primary
                is_primary=True
            )
            logger.info("Primary database engine initialized")
        
        # Replicas (reads) - Round-robin across multiple replicas
        replica_urls = getattr(self.settings, 'database_replica_urls', [])
        
        # If no explicit replicas, primary handles both
        if not replica_urls and primary_url:
            replica_urls = [primary_url]
        
        for i, replica_url in enumerate(replica_urls):
            url = self._normalize_url(replica_url)
            engine = self._create_engine(url, pool_size=10, is_primary=False)
            self._replica_engines.append(engine)
            logger.info(f"Replica {i+1} engine initialized")
        
        if not self._replica_engines and primary_url:
            # Fallback: use primary for reads too
            self._replica_engines = [self._primary_engine]
    
    def get_primary(self) -> AsyncEngine:
        """Get primary engine for writes."""
        if not self._primary_engine:
            raise RuntimeError("Primary database not initialized")
        return self._primary_engine
    
    def get_replica(self) -> AsyncEngine:
        """Get replica engine for reads (round-robin)."""
        if not self._replica_engines:
            raise RuntimeError("No replica databases available")
        
        # Simple round-robin selection
        engine = self._replica_engines[self._replica_index]
        self._replica_index = (self._replica_index + 1) % len(self._replica_engines)
        return engine
    
    async def close(self):
        """Close all engine connections."""
        if self._primary_engine:
            await self._primary_engine.dispose()
        
        for engine in self._replica_engines:
            if engine != self._primary_engine:
                await engine.dispose()
        
        logger.info("All database engines closed")


# Singleton routing manager
_routing_manager: Optional[DatabaseRoutingManager] = None


async def get_routing_manager() -> DatabaseRoutingManager:
    """Get or create the routing manager."""
    global _routing_manager
    if _routing_manager is None:
        _routing_manager = DatabaseRoutingManager()
        await _routing_manager.initialize()
    return _routing_manager


async def close_routing_manager():
    """Close routing manager on shutdown."""
    global _routing_manager
    if _routing_manager:
        await _routing_manager.close()
        _routing_manager = None


def get_primary_engine() -> AsyncEngine:
    """Get primary engine for writes."""
    if not _routing_manager:
        raise RuntimeError("Routing manager not initialized")
    return _routing_manager.get_primary()


def get_replica_engine() -> AsyncEngine:
    """Get replica engine for reads."""
    if not _routing_manager:
        raise RuntimeError("Routing manager not initialized")
    return _routing_manager.get_replica()
