"""Database fixtures for testing.

Provides db_session fixture with independent SQLite engine.
Supports both SQLite (unit/golden) and Postgres (integration) if configured.
"""

import os
import tempfile
import uuid

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from apps.backend.services.db_models import Base


@pytest_asyncio.fixture
async def db_session():
    """Transactional database session for testing.

    Creates independent SQLite database to avoid circular dependencies.
    """
    db_path = tempfile.mktemp(suffix=".db", prefix=f"test_{uuid.uuid4().hex}_")
    url = f"sqlite+aiosqlite:///{db_path}"

    engine = create_async_engine(
        url,
        echo=False,
        future=True,
        poolclass=NullPool,
    )

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    session = session_factory()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()
        await engine.dispose()
        try:
            os.remove(db_path)
        except FileNotFoundError:
            pass
