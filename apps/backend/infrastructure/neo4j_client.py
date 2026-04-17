"""
Neo4j client infrastructure - Async and sync graph database clients.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)

# Type aliases
Neo4jDriver = Any  # neo4j.GraphDatabase driver instance
AsyncNeo4jDriver = Any  # neo4j.AsyncGraphDatabase driver instance


class Neo4jDriverFactory:
    """Factory for creating Neo4j drivers."""
    
    _sync_instance: Optional[Neo4jDriver] = None
    _async_instance: Optional[AsyncNeo4jDriver] = None
    
    @classmethod
    def create_sync(cls) -> Optional[Neo4jDriver]:
        """Create synchronous Neo4j driver."""
        settings = get_settings()
        
        if not settings.neo4j_uri or not settings.neo4j_user:
            logger.info("Neo4j not configured, skipping driver creation")
            return None
        
        try:
            from neo4j import GraphDatabase
        except ImportError:
            logger.warning("neo4j package not installed")
            return None
        
        try:
            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
            cls._sync_instance = driver
            logger.info("Neo4j sync driver created successfully")
            return driver
        except Exception as e:
            logger.error(f"Failed to create Neo4j driver: {e}")
            return None
    
    @classmethod
    def create_async(cls) -> Optional[AsyncNeo4jDriver]:
        """Create asynchronous Neo4j driver."""
        settings = get_settings()
        
        if not settings.neo4j_uri or not settings.neo4j_user:
            logger.info("Neo4j not configured, skipping async driver creation")
            return None
        
        try:
            from neo4j import AsyncGraphDatabase
        except ImportError:
            logger.warning("neo4j package not installed")
            return None
        
        try:
            driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
            cls._async_instance = driver
            logger.info("Neo4j async driver created successfully")
            return driver
        except Exception as e:
            logger.error(f"Failed to create async Neo4j driver: {e}")
            return None
    
    @classmethod
    def get_sync(cls) -> Optional[Neo4jDriver]:
        """Get or create sync Neo4j driver."""
        if cls._sync_instance is None:
            cls._sync_instance = cls.create_sync()
        return cls._sync_instance
    
    @classmethod
    def get_async(cls) -> Optional[AsyncNeo4jDriver]:
        """Get or create async Neo4j driver."""
        if cls._async_instance is None:
            cls._async_instance = cls.create_async()
        return cls._async_instance
    
    @classmethod
    def close_sync(cls) -> None:
        """Close sync Neo4j driver."""
        if cls._sync_instance:
            try:
                cls._sync_instance.close()
                cls._sync_instance = None
                logger.info("Neo4j sync driver closed")
            except Exception as e:
                logger.error(f"Error closing Neo4j sync driver: {e}")
    
    @classmethod
    async def close_async(cls) -> None:
        """Close async Neo4j driver."""
        if cls._async_instance:
            try:
                await cls._async_instance.close()
                cls._async_instance = None
                logger.info("Neo4j async driver closed")
            except Exception as e:
                logger.error(f"Error closing Neo4j async driver: {e}")
    
    @classmethod
    def reset(cls) -> None:
        """Reset factory state (for testing)."""
        cls._sync_instance = None
        cls._async_instance = None


def get_neo4j_driver() -> Optional[Neo4jDriver]:
    """Get synchronous Neo4j driver."""
    return Neo4jDriverFactory.get_sync()


def get_async_neo4j_driver() -> Optional[AsyncNeo4jDriver]:
    """Get asynchronous Neo4j driver."""
    return Neo4jDriverFactory.get_async()


def close_neo4j_driver() -> None:
    """Close synchronous Neo4j driver."""
    Neo4jDriverFactory.close_sync()


async def close_async_neo4j_driver() -> None:
    """Close asynchronous Neo4j driver."""
    await Neo4jDriverFactory.close_async()
