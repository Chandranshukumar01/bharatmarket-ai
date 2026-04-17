"""Read/Write database session management.

2026 Industrial Grade: Automatic routing of queries to primary or replicas.
Uses SQLAlchemy sessions with routing logic.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.domain.common.db_routing import get_primary_engine, get_replica_engine, get_routing_manager


class RoutingAsyncSession(AsyncSession):
    """Session that routes reads to replicas and writes to primary."""
    
    def __init__(self, *args, is_read_only: bool = False, **kwargs):
        self._is_read_only = is_read_only
        super().__init__(*args, **kwargs)
    
    async def commit(self):
        """Commit - must use primary."""
        if self._is_read_only:
            raise RuntimeError("Cannot commit in read-only session")
        return await super().commit()
    
    async def flush(self, objects=None):
        """Flush - must use primary."""
        if self._is_read_only:
            raise RuntimeError("Cannot flush in read-only session")
        return await super().flush(objects)


@asynccontextmanager
async def get_read_session() -> AsyncIterator[AsyncSession]:
    """Get session for read-only queries (uses replicas).
    
    Usage:
        async with get_read_session() as session:
            result = await session.execute(select(User).where(User.id == 1))
            user = result.scalar_one()
    """
    engine = get_replica_engine()
    session_maker = async_sessionmaker(
        engine,
        class_=RoutingAsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    
    session = session_maker(is_read_only=True)
    try:
        yield session
    finally:
        await session.close()


@asynccontextmanager
async def get_write_session() -> AsyncIterator[AsyncSession]:
    """Get session for write operations (uses primary).
    
    Usage:
        async with get_write_session() as session:
            session.add(new_user)
            await session.commit()
    """
    engine = get_primary_engine()
    session_maker = async_sessionmaker(
        engine,
        class_=RoutingAsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    
    session = session_maker(is_read_only=False)
    try:
        yield session
    finally:
        await session.close()


@asynccontextmanager
async def get_session(read_only: bool = False) -> AsyncIterator[AsyncSession]:
    """Generic session getter with routing.
    
    Args:
        read_only: If True, uses replica. If False, uses primary.
    
    Usage:
        # Read query
        async with get_session(read_only=True) as session:
            users = await session.execute(select(User))
        
        # Write query
        async with get_session(read_only=False) as session:
            session.add(new_user)
            await session.commit()
    """
    if read_only:
        async with get_read_session() as session:
            yield session
    else:
        async with get_write_session() as session:
            yield session
