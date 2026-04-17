"""E2E A/B Test Integration - 2026 Chaos Testing Suite.

Full end-to-end validation of A/B testing with real infrastructure:
- 50 concurrent A/B assignments → 0 duplicates
- DB UNIQUE constraint enforcement
- Redis sticky assignment caching
- All variants returned consistently
- Integration with real PostgreSQL + Redis
"""

import asyncio
import pytest
import time
import uuid
from datetime import datetime, timedelta
from sqlalchemy import text, select

# Mark all tests as integration tests
pytestmark = [pytest.mark.integration]


class TestABIntegration:
    """End-to-end A/B testing with real infrastructure."""
    
    @pytest.fixture
    async def ab_test_setup(self, postgres_container, test_redis_client):
        """Create A/B test infrastructure in real database with proper FK hierarchy."""
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from backend.services.db_models import ABTest, ABTestVariant, Base
        
        db_url = postgres_container.get_connection_url().replace(
            "postgresql+psycopg2", "postgresql+asyncpg"
        )
        
        engine = create_async_engine(db_url)
        
        # Create schema
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async with async_session() as session:
            async with session.begin():
                # 2026 Best Practice: Create parent record first (Business) to satisfy FK
                business_id = uuid.uuid4()
                await session.execute(
                    text("""
                        INSERT INTO businesses (id, name, created_at)
                        VALUES (:id, :name, NOW())
                    """),
                    {
                        "id": str(business_id),
                        "name": "Test Business for A/B Test",
                    }
                )
                
                # Create A/B test with valid business_id FK
                test_id = uuid.uuid4()
                test = ABTest(
                    id=test_id,
                    business_id=business_id,
                    name="Integration Chaos Test",
                    status="active",
                    created_at=datetime.utcnow(),
                )
                session.add(test)
                
                # Create variants - ABTestVariant doesn't have created_at field
                variant_a = ABTestVariant(
                    id=uuid.uuid4(),
                    test_id=test_id,
                    name="control",
                    offer_details={"discount": 10, "description": "Standard offer"},
                    traffic_weight=0.5,
                )
                variant_b = ABTestVariant(
                    id=uuid.uuid4(),
                    test_id=test_id,
                    name="treatment",
                    offer_details={"discount": 20, "description": "Premium offer"},
                    traffic_weight=0.5,
                )
                session.add(variant_a)
                session.add(variant_b)
                # Transaction auto-commits when exiting begin context
        
        # NOW yield after transaction is committed - data is visible
        yield {
            "engine": engine,
            "test_id": str(test_id),
            "business_id": str(business_id),
            "variant_a_id": str(variant_a.id),
            "variant_b_id": str(variant_b.id),
            "redis": test_redis_client,
        }
        
        # Cleanup
        await engine.dispose()
    
    @pytest.mark.asyncio
    async def test_concurrent_ab_assignment_no_duplicates(self, ab_test_setup):
        """
        Verify 50 concurrent A/B assignments → 0 duplicates.
        
        Industry 2026 Pattern (Meta-style):
        - Same user, same test, 50 concurrent assignments
        - DB UNIQUE constraint prevents duplicates
        - Exactly 1 assignment record in DB
        - Redis caches for sticky assignment
        """
        from backend.services.optimization.ab_testing import CampaignABTest
        from backend.services.db_models import ABTestEvent
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import select, func
        
        setup = ab_test_setup
        engine = setup["engine"]
        test_id = setup["test_id"]
        business_id = setup["business_id"]
        user_id = f"chaos_user_{uuid.uuid4().hex[:8]}"
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async def assign_variant():
            """Single A/B assignment request."""
            async with async_session() as session:
                ab_test = CampaignABTest(session)
                # Configure Redis for sticky assignment
                ab_test.redis = setup["redis"]
                
                result = await ab_test.assign_variant(
                    business_id=business_id,
                    test_id=test_id,
                    user_id=user_id
                )
                return result
        
        # Launch 50 concurrent assignments
        print(f"\n🔥 A/B Chaos Test: 50 concurrent assignments")
        print(f"   Test ID: {test_id[:20]}...")
        print(f"   User ID: {user_id}")
        
        start = time.time()
        tasks = [assign_variant() for _ in range(50)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        duration = time.time() - start
        
        # Filter out exceptions
        successful_results = [r for r in results if not isinstance(r, Exception)]
        exceptions = [r for r in results if isinstance(r, Exception)]
        
        # Count assignments
        assignments = [r for r in successful_results if r.get("assignment_type") == "new"]
        cached = [r for r in successful_results if r.get("assignment_type") == "existing"]
        
        # Verify in DB - should have exactly 1 event
        async with async_session() as session:
            result = await session.execute(
                select(func.count()).select_from(ABTestEvent).where(
                    ABTestEvent.test_id == uuid.UUID(test_id),
                    ABTestEvent.user_id == user_id
                )
            )
            db_count = result.scalar()
        
        # Get assigned variant
        variant_ids = [r.get("variant_id") for r in successful_results if r.get("variant_id")]
        unique_variants = set(variant_ids)
        
        print(f"   ✅ Total requests: 50")
        print(f"   ✅ Successful: {len(successful_results)}")
        print(f"   ✅ New assignments: {len(assignments)}")
        print(f"   ✅ Cached returns: {len(cached)}")
        print(f"   ✅ DB events: {db_count}")
        print(f"   ✅ Unique variants: {len(unique_variants)}")
        print(f"   ✅ Duration: {duration:.2f}s")
        print(f"   ✅ Errors: {len(exceptions)}")
        
        # Assertions
        assert len(assignments) == 1, f"Expected 1 new assignment, got {len(assignments)}"
        assert db_count == 1, f"Expected 1 DB event, got {db_count}"
        assert len(unique_variants) == 1, f"Expected 1 unique variant, got {len(unique_variants)}"
        
        if exceptions:
            for e in exceptions[:3]:  # Show first 3 errors
                print(f"   ⚠️  Error: {type(e).__name__}: {str(e)[:50]}")
    
    @pytest.mark.asyncio
    async def test_ab_sticky_assignment_consistency(self, ab_test_setup):
        """
        Verify sticky assignment returns consistent variant.
        
        Pattern:
        - First assignment gets variant A or B
        - Subsequent requests return SAME variant (sticky)
        - Redis caches the assignment
        """
        from backend.services.optimization.ab_testing import CampaignABTest
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker
        
        setup = ab_test_setup
        engine = setup["engine"]
        test_id = setup["test_id"]
        business_id = setup["business_id"]
        user_id = f"sticky_user_{uuid.uuid4().hex[:8]}"
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async def get_assignment():
            async with async_session() as session:
                ab_test = CampaignABTest(session)
                ab_test.redis = setup["redis"]
                
                return await ab_test.assign_variant(
                    business_id=business_id,
                    test_id=test_id,
                    user_id=user_id
                )
        
        # Get assignment 5 times
        results = []
        for i in range(5):
            result = await get_assignment()
            results.append(result)
        
        # All should return same variant
        variant_ids = [r.get("variant_id") for r in results if r.get("variant_id")]
        unique_variants = set(variant_ids)
        
        # First should be "new", rest "existing" (sticky)
        assignment_types = [r.get("assignment_type") for r in results]
        
        print(f"\n🔥 Sticky Assignment Test:")
        print(f"   ✅ Requests: 5")
        print(f"   ✅ Unique variants: {len(unique_variants)}")
        print(f"   ✅ Assignment types: {assignment_types}")
        
        assert len(unique_variants) == 1, f"Sticky assignment failed: {len(unique_variants)} variants"
        assert assignment_types[0] == "new", "First should be new"
        assert all(t == "existing" for t in assignment_types[1:]), "Rest should be existing"
    
    @pytest.mark.asyncio
    async def test_ab_different_users_get_variants(self, ab_test_setup):
        """
        Verify different users get assigned to variants.
        
        Pattern:
        - 10 different users
        - Each gets assigned to a variant
        - Distribution should be roughly 50/50
        """
        from backend.services.optimization.ab_testing import CampaignABTest
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker
        
        setup = ab_test_setup
        engine = setup["engine"]
        test_id = setup["test_id"]
        business_id = setup["business_id"]
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async def assign_user(user_id: str):
            async with async_session() as session:
                ab_test = CampaignABTest(session)
                ab_test.redis = setup["redis"]
                
                return await ab_test.assign_variant(
                    business_id=business_id,
                    test_id=test_id,
                    user_id=user_id
                )
        
        # Assign 10 different users
        user_ids = [f"user_{i}_{uuid.uuid4().hex[:6]}" for i in range(10)]
        tasks = [assign_user(uid) for uid in user_ids]
        results = await asyncio.gather(*tasks)
        
        # Count variant distribution
        variant_a_id = setup["variant_a_id"]
        variant_b_id = setup["variant_b_id"]
        
        variant_a_count = sum(1 for r in results if r.get("variant_id") == variant_a_id)
        variant_b_count = sum(1 for r in results if r.get("variant_id") == variant_b_id)
        
        print(f"\n🔥 Variant Distribution Test:")
        print(f"   ✅ Users assigned: {len(results)}")
        print(f"   ✅ Variant A: {variant_a_count}")
        print(f"   ✅ Variant B: {variant_b_count}")
        
        # Should have assignments to both variants (rough distribution)
        assert variant_a_count + variant_b_count == 10, "All users should be assigned"
        assert variant_a_count > 0, "Should have some A assignments"
        assert variant_b_count > 0, "Should have some B assignments"


class TestABEdgeCases:
    """Edge cases and error scenarios for A/B testing."""
    
    @pytest.mark.asyncio
    async def test_ab_inactive_test_returns_none(self, ab_test_setup):
        """
        Verify inactive test returns no variant.
        
        Pattern:
        - Create inactive test
        - Assignment should return None
        """
        from backend.services.optimization.ab_testing import CampaignABTest
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker
        from backend.services.db_models import ABTest
        
        setup = ab_test_setup
        engine = setup["engine"]
        
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        
        async with async_session() as session:
            async with session.begin():
                # Create inactive test
                inactive_test_id = uuid.uuid4()
                inactive_test = ABTest(
                    id=inactive_test_id,
                    business_id=uuid.uuid4(),
                    name="Inactive Test",
                    status="inactive",  # Not active
                    created_at=datetime.utcnow(),
                )
                session.add(inactive_test)
                await session.flush()
        
        # Try to assign to inactive test
        async with async_session() as session:
            ab_test = CampaignABTest(session)
            result = await ab_test.assign_variant(
                business_id=str(inactive_test.business_id),
                test_id=str(inactive_test_id),
                user_id="test_user"
            )
        
        print(f"\n🔥 Inactive Test Handling:")
        print(f"   ✅ Inactive test returned: {result.get('variant_id')}")
        
        # Should return no variant for inactive test
        assert result.get("variant_id") is None, "Inactive test should return no variant"
