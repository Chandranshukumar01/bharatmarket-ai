"""Database fixtures - SQLite engines and ORM sessions.

Provides real ORM testing with SQLite in-memory and file-based databases.
"""
import os
import tempfile
import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from apps.backend.services.db_models import Base


@pytest_asyncio.fixture
async def async_sqlite_engine():
    """Create async SQLite in-memory engine for ORM testing.
    
    2026 Fix: Uses NullPool + file-based SQLite for shared state across connections.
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
async def db_session(async_sqlite_engine):
    """Create fresh async session with transaction rollback after test.
    
    2026 Fix: Explicit rollback + close prevents state leakage and
    connection pool exhaustion that causes test hangs.
    """
    async_session = sessionmaker(
        async_sqlite_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    session = async_session()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()


@pytest.fixture(scope="session")
def sync_sqlite_engine():
    """Create sync SQLite in-memory engine for non-async ORM testing."""
    from sqlalchemy import create_engine
    
    engine = create_engine("sqlite:///:memory", echo=False, future=True)
    Base.metadata.create_all(engine)
    
    yield engine
    
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def sync_db_session(sync_sqlite_engine):
    """Create fresh sync session with transaction rollback after test."""
    from sqlalchemy.orm import Session
    
    with Session(sync_sqlite_engine) as session:
        yield session
        session.rollback()


@pytest_asyncio.fixture
async def ab_test_models(db_session):
    """Create ABTest models for testing."""
    from backend.services.db_models import ABTest, ABTestVariant, ABTestEvent
    from datetime import datetime, timedelta
    
    # Create test
    test_id = str(uuid.uuid4())
    test = ABTest(
        id=test_id,
        name="Test Campaign Generation",
        test_type="prompt_variant",
        status="active",
        started_at=datetime.utcnow(),
        ended_at=None,
        traffic_allocation=0.5,
        created_at=datetime.utcnow(),
    )
    db_session.add(test)
    await db_session.flush()
    
    # Create variants
    variant_a = ABTestVariant(
        id=str(uuid.uuid4()),
        test_id=test_id,
        name="variant_a",
        config={"prompt": "Generate a campaign for {city}"},
        traffic_weight=0.5,
        created_at=datetime.utcnow(),
    )
    variant_b = ABTestVariant(
        id=str(uuid.uuid4()),
        test_id=test_id,
        name="variant_b",
        config={"prompt": "Create marketing for {city}"},
        traffic_weight=0.5,
        created_at=datetime.utcnow(),
    )
    db_session.add(variant_a)
    db_session.add(variant_b)
    await db_session.flush()
    
    # Create some events
    event1 = ABTestEvent(
        id=str(uuid.uuid4()),
        variant_id=variant_a.id,
        test_id=test_id,
        user_id="user_123",
        event_type="conversion",
        value=100.0,
        created_at=datetime.utcnow(),
    )
    db_session.add(event1)
    await db_session.flush()
    
    yield {
        "test": test,
        "variant_a": variant_a,
        "variant_b": variant_b,
        "event": event1,
        "session": db_session,
    }

    await db_session.rollback()


@pytest_asyncio.fixture
async def campaign_run_models(db_session):
    """Create CampaignRun and CampaignOutcome models for testing."""
    from backend.services.db_models import CampaignRun, CampaignOutcome
    from datetime import datetime, timedelta
    
    # Create campaign
    campaign = CampaignRun(
        id=1,
        city="mumbai",
        festival="diwali",
        business_type="retail",
        budget=50000.0,
        expected_roi=2.5,
        status="active",
        created_at=datetime.utcnow(),
    )
    db_session.add(campaign)
    await db_session.flush()
    
    # Create outcomes
    outcomes = []
    for i in range(5):
        outcome = CampaignOutcome(
            id=i + 1,
            campaign_run_id=1,
            timestamp=datetime.utcnow() - timedelta(days=i),
            impressions=1000 + i * 100,
            clicks=100 + i * 10,
            conversions=10 + i,
            spend=500.0 + i * 50,
            revenue=1500.0 + i * 150,
            engagement_score=0.6 + i * 0.05,
        )
        outcomes.append(outcome)
        db_session.add(outcome)
    await db_session.flush()
    
    yield {
        "campaign": campaign,
        "outcomes": outcomes,
        "session": db_session,
    }

    await db_session.rollback()
