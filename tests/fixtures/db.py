"""Database fixtures for testing.

Provides db_session fixture that automatically uses the engine from app.state.
Supports both SQLite (unit/golden) and Postgres (integration) if configured.
"""
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

@pytest_asyncio.fixture
async def db_session(golden_path_client):
    """Transactional database session for testing.
    
    Automatically uses the engine injected into the app by golden_path_client.
    """
    from tests.integration.test_app import test_app
    
    if not hasattr(test_app.state, "engine") or test_app.state.engine is None:
        # Fallback to creating a memory engine if not already set
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy.pool import StaticPool
        from backend.core.db.models import Base
        
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        test_app.state.engine = engine

    session_factory = async_sessionmaker(
        test_app.state.engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    session = session_factory()
    # Use a transaction for the duration of the test
    transaction = await session.begin()
    
    try:
        yield session
    finally:
        # Always rollback to keep test isolation
        await transaction.rollback()
        await session.close()
