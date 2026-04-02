"""Repository Pattern implementation for BharatMarket AI.

2026 Industrial Standard: All data access goes through repositories,
never direct session.execute() in business logic.
"""

from typing import AsyncGenerator, TypeVar, Generic, Optional, Any
from contextlib import asynccontextmanager

from backend.services.db import get_async_session

T = TypeVar('T')


class BaseRepository(Generic[T]):
    """Abstract base for all repositories.
    
    Provides common CRUD operations with defensive type checking
    to handle test mock edge cases gracefully.
    """
    
    def __init__(self, session):
        self.session = session
    
    async def get_by_id(self, id: Any) -> Optional[T]:
        """Get entity by ID. Returns None if not found."""
        raise NotImplementedError
    
    async def exists(self, id: Any) -> bool:
        """Check if entity exists. Returns bool (never MagicMock)."""
        raise NotImplementedError
    
    def _is_valid_instance(self, obj, expected_type) -> bool:
        """Defensive check: is obj a real model instance, not MagicMock/coroutine.
        
        This prevents MagicMock truthiness bugs in production and tests.
        """
        if obj is None:
            return False
        # Handle coroutine leaks from test mocks
        import asyncio
        if asyncio.iscoroutine(obj):
            return False
        # Handle MagicMock objects
        if type(obj).__name__ == 'MagicMock':
            return False
        if not hasattr(obj, '__class__'):
            return False
        return isinstance(obj, expected_type)


class RepositoryFactory:
    """Factory for creating repository instances with session management.
    
    Usage:
        async with RepositoryFactory.get_repository(SomeRepository) as repo:
            result = await repo.get_by_id("123")
    """
    
    @staticmethod
    @asynccontextmanager
    async def get_repository(repo_class) -> AsyncGenerator:
        """Get repository instance with managed session."""
        async with get_async_session() as session:
            if session is None:
                raise RuntimeError("Database not available")
            yield repo_class(session)
