"""Database isolation for production-resilient tests.

Provides:
- Transaction-per-test rollback
- Clean state between tests
- Proper async session handling
"""

import os
import tempfile
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

try:
    from apps.backend.services.db_models import Base
except ImportError:
    from backend.services.db_models import Base


@pytest_asyncio.fixture
async def isolated_db_engine():
    """Create isolated SQLite engine for each test.
    
    Uses file-based SQLite (not :memory:) for proper connection sharing.
    Each test gets a unique temp database that is cleaned up after.
    """
    db_path = tempfile.mktemp(suffix='.db', prefix=f'test_{uuid.uuid4().hex}_')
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
    
    yield engine
    
    # Cleanup
    await engine.dispose()
    try:
        os.remove(db_path)
    except FileNotFoundError:
        pass


@pytest_asyncio.fixture
async def db_session(isolated_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Fresh async session with automatic rollback after test.
    
    This ensures test isolation - no data persists between tests.
    
    Usage:
        async def test_with_db(db_session):
            db_session.add(some_model)
            await db_session.commit()
            # Data automatically rolled back after test
    """
    async_session = sessionmaker(
        isolated_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    session = async_session()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()


@pytest_asyncio.fixture
async def client_with_db(async_client, db_session):
    """Async client with DB session wired into app dependencies.
    
    This ensures the API uses the same isolated session as the test,
    allowing assertions on database state after API calls.
    
    Usage:
        async def test_api_persists_data(client_with_db, db_session):
            response = await client_with_db.post("/api/items", json={...})
            # Query db_session directly to verify persistence
            result = await db_session.execute(select(Item))
            assert result.scalar_one_or_none() is not None
    """
    try:
        from apps.backend.db.session_unified import get_db_session
    except ImportError:
        from backend.db.session_unified import get_db_session
    
    # Override the app's DB dependency
    async def _override_get_db():
        yield db_session
    
    # Access the FastAPI app through the ASGI transport
    app = async_client._transport.app
    app.dependency_overrides[get_db_session] = _override_get_db
    
    yield async_client
    
    # Cleanup: remove override
    app.dependency_overrides.pop(get_db_session, None)


@pytest.fixture
async def golden_path_db(db_session):
    """Pre-configured DB for golden path tests.
    
    Sets up minimal required data for campaign generation tests.
    """
    # The golden path test creates its own data via API calls
    # This fixture just ensures clean isolated state
    yield db_session
