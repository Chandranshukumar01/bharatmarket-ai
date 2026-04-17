"""Base Repository for BharatMarket AI.

Provides common repository pattern for database access.
"""

from typing import TypeVar, Generic, Optional, List, Type, AsyncIterator
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Base repository with common CRUD operations.

    2026 Standard: All repositories extend this base class.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, id: str) -> Optional[T]:
        """Get entity by ID."""
        raise NotImplementedError

    async def save(self, entity: T) -> T:
        """Save entity."""
        raise NotImplementedError

    async def delete(self, entity: T) -> None:
        """Delete entity."""
        raise NotImplementedError

    async def list_all(self) -> List[T]:
        """List all entities."""
        raise NotImplementedError


class RepositoryFactory:
    """Factory for creating repository instances with proper session management.

    2026 Standard: Centralized repository instantiation with async context manager support.
    """

    _session: Optional[AsyncSession] = None

    @classmethod
    def set_session(cls, session: AsyncSession):
        """Set the default session for the factory."""
        cls._session = session

    @classmethod
    @asynccontextmanager
    async def get_repository(cls, repo_class: Type[T]) -> AsyncIterator[T]:
        """Get a repository instance with session management.

        Args:
            repo_class: The repository class to instantiate

        Yields:
            Repository instance with session
        """
        # Import here to avoid circular imports
        from backend.db.config import get_async_session

        session = cls._session
        if session is None:
            session = await get_async_session().__anext__()

        try:
            yield repo_class(session)
        finally:
            # Session lifecycle managed by caller
            pass


__all__ = ["BaseRepository", "RepositoryFactory"]
