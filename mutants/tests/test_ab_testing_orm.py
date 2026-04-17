"""
Day 3: ab_testing.py ORM tests using SQLite in-memory database
Target: 58% → 90% coverage
Uses shared SQLite fixtures from conftest.py
"""

import pytest
from datetime import datetime
import uuid

from sqlalchemy import select

from backend.services.optimization.ab_testing import CampaignABTest, ConsistentHash
from backend.services.db_models import ABTest, ABTestVariant, ABTestEvent


class TestConsistentHash:
    """Test ConsistentHash utility class - lines 23-30"""

    def test_get_bucket_deterministic(self):
        """Test consistent hashing produces same bucket for same key."""
        hash_util = ConsistentHash()
        
        key = "business_123:user_456:test_789"
        bucket1 = hash_util.get_bucket(key, 4)
        bucket2 = hash_util.get_bucket(key, 4)
        
        assert bucket1 == bucket2
        assert 0 <= bucket1 < 4

    def test_get_bucket_distribution(self):
        """Test hashing distributes keys across buckets."""
        hash_util = ConsistentHash()
        
        buckets = set()
        for i in range(100):
            bucket = hash_util.get_bucket(f"key_{i}", 4)
            buckets.add(bucket)
        
        # Should use multiple buckets
        assert len(buckets) > 1


class TestAssignVariant:
    """Test assign_variant() with real ORM - lines 40-126"""

    @pytest.mark.asyncio
    async def test_assign_variant_no_active_test(self, db_session):
        """Test lines 59-61: No active test found."""
        ab_test = CampaignABTest(db_session)
        
        result = await ab_test.assign_variant(
            business_id="biz_123",
            test_id=str(uuid.uuid4()),  # Non-existent test ID
            user_id="user_456"
        )
        
        assert result["variant_id"] is None
        assert result["reason"] == "no_active_test"

    @pytest.mark.asyncio
    async def test_assign_variant_winner_already_selected(self, db_session):
        """Test lines 64-72: Winner already selected, return winner."""
        ab_test = CampaignABTest(db_session)
        
        # Create test with winner
        test_id = uuid.uuid4()
        variant_id = uuid.uuid4()
        
        # Create variant first
        test = ABTest(
            id=test_id,
            name="Test with Winner",
            business_id=uuid.uuid4(),
            status="active",  # Status should be active for assign_variant to find it
        )
        db_session.add(test)
        await db_session.flush()
        
        # Create variant
        winner = ABTestVariant(
            id=variant_id,
            test_id=test_id,
            name="winner_variant",
            traffic_weight=1.0,
        )
        db_session.add(winner)
        await db_session.flush()
        
        # Now set as winner
        test.winner_variant_id = variant_id
        await db_session.commit()
        
        result = await ab_test.assign_variant(
            business_id="biz_123",
            test_id=str(test_id),
            user_id="user_456"
        )
        
        assert result["variant_id"] == str(variant_id)
        assert result["is_winner"] is True
        assert result["variant_name"] == "winner_variant"

    @pytest.mark.asyncio
    async def test_assign_variant_no_variants(self, db_session):
        """Test lines 80-82: Active test but no variants."""
        ab_test = CampaignABTest(db_session)
        
        # Create test without variants
        test = ABTest(
            id=uuid.uuid4(),
            name="Test No Variants",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.commit()
        
        result = await ab_test.assign_variant(
            business_id="biz_123",
            test_id=str(test.id),
            user_id="user_456"
        )
        
        assert result["variant_id"] is None
        assert result["reason"] == "no_variants"

    @pytest.mark.asyncio
    async def test_assign_variant_sticky_assignment(self, db_session):
        """Test lines 85-99: User already has assignment, return sticky variant."""
        ab_test = CampaignABTest(db_session)
        
        # Create test and variant
        test_id = uuid.uuid4()
        variant_id = uuid.uuid4()
        
        test = ABTest(
            id=test_id,
            name="Sticky Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        variant = ABTestVariant(
            id=variant_id,
            test_id=test_id,
            name="variant_a",
            traffic_weight=1.0,
        )
        db_session.add(variant)
        await db_session.flush()
        
        # Create existing assignment event
        event = ABTestEvent(
            id=uuid.uuid4(),
            test_id=test_id,
            variant_id=variant_id,
            user_id="user_456",
            event_type="assignment",
        )
        db_session.add(event)
        await db_session.commit()
        
        result = await ab_test.assign_variant(
            business_id="biz_123",
            test_id=str(test_id),
            user_id="user_456"
        )
        
        assert result["variant_id"] == str(variant_id)
        assert result["is_sticky"] is True
        assert result["variant_name"] == "variant_a"

    @pytest.mark.asyncio
    async def test_assign_variant_new_assignment(self, db_session):
        """Test lines 101-126: New user assignment via consistent hashing."""
        ab_test = CampaignABTest(db_session)
        
        # Create test with multiple variants
        test_id = uuid.uuid4()
        test = ABTest(
            id=test_id,
            name="Hash Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        for i in range(4):
            variant = ABTestVariant(
                id=uuid.uuid4(),
                test_id=test_id,
                name=f"variant_{i}",
                traffic_weight=0.25,
            )
            db_session.add(variant)
        await db_session.commit()
        
        result = await ab_test.assign_variant(
            business_id="biz_123",
            test_id=str(test_id),
            user_id="new_user_789"
        )
        
        assert result["variant_id"] is not None
        assert result["is_sticky"] is False
        assert "bucket" in result
        
        # Verify event was logged
        events_result = await db_session.execute(
            select(ABTestEvent).where(ABTestEvent.user_id == "new_user_789")
        )
        events = list(events_result.scalars().all())
        assert len(events) == 1
        assert events[0].event_type == "assignment"


class TestRecordConversion:
    """Test record_conversion() with real ORM - lines 128-172"""

    @pytest.mark.asyncio
    async def test_record_conversion_success(self, db_session):
        """Test lines 146-168: Successful conversion recording."""
        ab_test = CampaignABTest(db_session)
        
        # Create test and variant
        test_id = uuid.uuid4()
        variant_id = uuid.uuid4()
        
        test = ABTest(
            id=test_id,
            name="Conversion Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        variant = ABTestVariant(
            id=variant_id,
            test_id=test_id,
            name="variant_a",
            traffic_weight=1.0,
            conversions=0,
            total_conversion_value=0.0,
        )
        db_session.add(variant)
        await db_session.commit()
        
        result = await ab_test.record_conversion(
            test_id=str(test_id),
            variant_id=str(variant_id),
            user_id="user_123",
            conversion_value=99.99
        )
        
        assert result is True
        
        # Verify variant updated
        await db_session.refresh(variant)
        assert variant.conversions == 1
        assert variant.total_conversion_value == 99.99
        
        # Verify event logged
        events_result = await db_session.execute(
            select(ABTestEvent).where(ABTestEvent.event_type == "conversion")
        )
        events = list(events_result.scalars().all())
        assert len(events) == 1
        assert events[0].value == 99.99


class TestGetTestStatistics:
    """Test get_test_statistics() with real ORM - lines 174-217"""

    @pytest.mark.asyncio
    async def test_get_statistics_with_data(self, db_session):
        """Test lines 174-217: Get stats with real variant data."""
        ab_test = CampaignABTest(db_session)
        
        # Create test with variants that have data
        test_id = uuid.uuid4()
        test = ABTest(
            id=test_id,
            name="Stats Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        variant_a_id = uuid.uuid4()
        variant_b_id = uuid.uuid4()
        
        variant_a = ABTestVariant(
            id=variant_a_id,
            test_id=test_id,
            name="variant_a",
            traffic_weight=0.5,
            impressions=1000,
            conversions=50,
            total_conversion_value=5000.0,
        )
        variant_b = ABTestVariant(
            id=variant_b_id,
            test_id=test_id,
            name="variant_b",
            traffic_weight=0.5,
            impressions=1000,
            conversions=75,
            total_conversion_value=7500.0,
        )
        db_session.add(variant_a)
        db_session.add(variant_b)
        await db_session.commit()
        
        stats = await ab_test.get_test_statistics(str(test_id))
        
        assert stats["test_id"] == str(test_id)
        assert len(stats["variants"]) == 2
        assert stats["total_impressions"] == 2000
        assert stats["total_conversions"] == 125
        assert stats["chi_square"] is not None
        
        # Verify conversion rates
        variant_stats = {v["name"]: v for v in stats["variants"]}
        assert variant_stats["variant_a"]["conversion_rate"] == 5.0  # 50/1000
        assert variant_stats["variant_b"]["conversion_rate"] == 7.5  # 75/1000


class TestCalculateChiSquare:
    """Test _calculate_chi_square() with real data - lines 219-257"""

    @pytest.mark.asyncio
    async def test_chi_square_insufficient_variants(self, db_session):
        """Test lines 230-231, 242-243: Need at least 2 variants."""
        ab_test = CampaignABTest(db_session)
        
        test_id = uuid.uuid4()
        test = ABTest(
            id=test_id,
            name="Single Variant Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        # Only one variant
        variant = ABTestVariant(
            id=uuid.uuid4(),
            test_id=test_id,
            name="only_variant",
            traffic_weight=1.0,
        )
        db_session.add(variant)
        await db_session.commit()
        
        result = await ab_test._calculate_chi_square(str(test_id))
        assert result is None

    @pytest.mark.asyncio
    async def test_chi_square_calculation_success(self, db_session):
        """Test lines 245-254: Successful chi-square calculation."""
        ab_test = CampaignABTest(db_session)
        
        test_id = uuid.uuid4()
        test = ABTest(
            id=test_id,
            name="Chi Square Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        # Two variants with significantly different conversion rates
        variant_a = ABTestVariant(
            id=uuid.uuid4(),
            test_id=test_id,
            name="variant_a",
            traffic_weight=0.5,
            impressions=1000,
            conversions=30,  # 3% conversion
        )
        variant_b = ABTestVariant(
            id=uuid.uuid4(),
            test_id=test_id,
            name="variant_b",
            traffic_weight=0.5,
            impressions=1000,
            conversions=80,  # 8% conversion
        )
        db_session.add(variant_a)
        db_session.add(variant_b)
        await db_session.commit()
        
        result = await ab_test._calculate_chi_square(str(test_id))
        
        assert result is not None
        assert "chi2" in result
        assert "p_value" in result
        assert "is_significant" in result
        assert result["degrees_of_freedom"] == 1


class TestCheckStatisticalSignificance:
    """Test check_statistical_significance() - lines 259-293"""

    @pytest.mark.asyncio
    async def test_check_significance_no_chi_square(self, db_session):
        """Test lines 267-268: No chi-square result means no significance."""
        ab_test = CampaignABTest(db_session)
        
        test_id = uuid.uuid4()
        test = ABTest(
            id=test_id,
            name="No Significance Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        # Only one variant - can't calculate significance
        variant = ABTestVariant(
            id=uuid.uuid4(),
            test_id=test_id,
            name="only_variant",
            traffic_weight=1.0,
        )
        db_session.add(variant)
        await db_session.commit()
        
        result = await ab_test.check_statistical_significance(str(test_id))
        assert result is None


class TestSelectWinner:
    """Test select_winner() with real ORM - lines 295-320"""

    @pytest.mark.asyncio
    async def test_select_winner_success(self, db_session):
        """Test lines 305-316: Successfully select winner."""
        ab_test = CampaignABTest(db_session)
        
        test_id = uuid.uuid4()
        variant_id = uuid.uuid4()
        
        test = ABTest(
            id=test_id,
            name="Winner Test",
            business_id=uuid.uuid4(),
            status="active",
        )
        db_session.add(test)
        await db_session.flush()
        
        winner = ABTestVariant(
            id=variant_id,
            test_id=test_id,
            name="winning_variant",
            traffic_weight=1.0,
        )
        db_session.add(winner)
        await db_session.commit()
        
        result = await ab_test.select_winner(str(test_id), str(variant_id))
        
        assert result is True
        
        # Verify test updated
        await db_session.refresh(test)
        assert test.winner_variant_id == variant_id
        assert test.status == "completed"
        assert test.completed_at is not None

    @pytest.mark.asyncio
    async def test_select_winner_test_not_found(self, db_session):
        """Test lines 307-308: Test not found returns False."""
        ab_test = CampaignABTest(db_session)
        
        result = await ab_test.select_winner(str(uuid.uuid4()), str(uuid.uuid4()))
        assert result is False


class TestCreateTest:
    """Test create_test() with real ORM - lines 322-357"""

    @pytest.mark.asyncio
    async def test_create_test_success(self, db_session):
        """Test lines 335-357: Successfully create test with variants."""
        ab_test = CampaignABTest(db_session)
        
        variants = [
            {
                "name": "control",
                "description": "Control variant",
                "offer_details": {"discount": 10},
                "traffic_percentage": 50,
            },
            {
                "name": "treatment",
                "description": "Treatment variant",
                "offer_details": {"discount": 20},
                "traffic_percentage": 50,
            },
        ]
        
        test_id_str = await ab_test.create_test(
            name="New A/B Test",
            business_id=str(uuid.uuid4()),
            variants=variants
        )
        
        assert test_id_str is not None
        test_id = uuid.UUID(test_id_str)
        
        # Verify test created
        test_result = await db_session.execute(
            select(ABTest).where(ABTest.id == test_id)
        )
        test = test_result.scalar_one_or_none()
        assert test is not None
        assert test.name == "New A/B Test"
        assert test.status == "active"
        
        # Verify variants created
        variants_result = await db_session.execute(
            select(ABTestVariant).where(ABTestVariant.test_id == test_id)
        )
        created_variants = list(variants_result.scalars().all())
        assert len(created_variants) == 2
        
        variant_names = {v.name for v in created_variants}
        assert "control" in variant_names
        assert "treatment" in variant_names

    @pytest.mark.asyncio
    async def test_create_test_default_traffic_percentage(self, db_session):
        """Test lines 349-351: Default traffic percentage calculation."""
        ab_test = CampaignABTest(db_session)
        
        # 4 variants, no traffic_percentage specified
        variants = [
            {"name": f"variant_{i}"}
            for i in range(4)
        ]
        
        test_id_str = await ab_test.create_test(
            name="Equal Distribution Test",
            business_id=str(uuid.uuid4()),
            variants=variants
        )
        test_id = uuid.UUID(test_id_str)
        
        # Verify variants have default 25% each
        variants_result = await db_session.execute(
            select(ABTestVariant).where(ABTestVariant.test_id == test_id)
        )
        created_variants = list(variants_result.scalars().all())
        
        for variant in created_variants:
            assert variant.traffic_percentage == 25.0
