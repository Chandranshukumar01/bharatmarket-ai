"""Comprehensive tests for segmentation_service.py - Phase 5 coverage uplift.

Targets: segmentation_service.py (425 lines, 15% coverage -> 80%+ target)
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch, ANY
from uuid import UUID, uuid4

from backend.services.segmentation_service import (
    SegmentationService,
    get_segmentation_service,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_db():
    """Mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.get = AsyncMock()
    db.add = MagicMock()
    db.add_all = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.fixture
def sample_customer():
    """Sample customer data."""
    return {
        "id": uuid4(),
        "business_id": uuid4(),
        "total_orders": 15,
        "total_revenue": 25000.0,
        "avg_order_value": 1666.0,
        "last_order_at": datetime.utcnow() - timedelta(days=10),
        "first_order_at": datetime.utcnow() - timedelta(days=100),
        "discount_usage_rate": 0.2,
        "city_tier": 1,
        "preferred_language": "hi",
    }


@pytest.fixture
def sample_segment():
    """Sample segment data."""
    return {
        "segment_id": uuid4(),
        "business_id": uuid4(),
        "name": "Champions",
        "description": "High value customers",
        "segment_type": "auto",
        "criteria": {
            "total_orders_min": 10,
            "days_since_last_order_max": 30,
            "avg_order_value_min": 1000,
        },
        "customer_count": 0,
        "total_campaigns_sent": 50,
        "avg_open_rate": 0.75,
        "avg_click_rate": 0.35,
        "avg_conversion_rate": 0.15,
        "is_active": True,
    }


# ============================================================================
# SegmentationService Initialization Tests
# ============================================================================

class TestSegmentationServiceInit:
    """Tests for SegmentationService initialization."""

    def test_initialization(self, mock_db):
        """Test service initialization with database session."""
        service = SegmentationService(db=mock_db)
        assert service.db == mock_db

    def test_default_segments_defined(self):
        """Test default segment definitions exist."""
        # Access through the class
        segments = SegmentationService.DEFAULT_SEGMENTS
        
        assert "champions" in segments
        assert "loyal_customers" in segments
        assert "new_customers" in segments
        assert "at_risk" in segments
        assert "hibernating" in segments

    def test_default_segment_structure(self):
        """Test default segment definition structure."""
        segment = SegmentationService.DEFAULT_SEGMENTS["champions"]
        
        assert "name" in segment
        assert "description" in segment
        assert "criteria" in segment
        assert "priority" in segment
        
        # Champions should have high order requirement
        assert segment["criteria"]["total_orders_min"] == 10


# ============================================================================
# auto_segment_business Tests
# ============================================================================

class TestAutoSegmentBusiness:
    """Tests for auto_segment_business method."""

    @pytest.mark.asyncio
    async def test_auto_segment_creates_segments(self, mock_db, sample_segment):
        """Test auto-segmentation creates segments."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock _get_recent_segments to return None (no existing segments)
        service._get_recent_segments = AsyncMock(return_value=None)
        
        # Mock _get_or_create_segment to return a mock segment
        mock_segment = MagicMock()
        mock_segment.segment_id = sample_segment["segment_id"]
        service._get_or_create_segment = AsyncMock(return_value=mock_segment)
        
        # Mock _calculate_segment_memberships
        service._calculate_segment_memberships = AsyncMock(return_value=10)
        
        segments = await service.auto_segment_business(business_id)
        
        # Should create segments for all default segment types
        assert len(segments) == len(SegmentationService.DEFAULT_SEGMENTS)
        service._get_or_create_segment.assert_called()

    @pytest.mark.asyncio
    async def test_auto_segment_skips_if_recent(self, mock_db, sample_segment):
        """Test auto-segmentation skips if recent segments exist."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock _get_recent_segments to return existing segments
        existing_segment = MagicMock()
        service._get_recent_segments = AsyncMock(return_value=[existing_segment])
        
        segments = await service.auto_segment_business(business_id)
        
        # Should return existing segments without recreating
        assert segments == [existing_segment]

    @pytest.mark.asyncio
    async def test_auto_segment_force_recalculation(self, mock_db):
        """Test force recalculation ignores recent segments."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock _get_recent_segments to return existing segments
        existing_segment = MagicMock()
        service._get_recent_segments = AsyncMock(return_value=[existing_segment])
        
        # Mock other methods
        mock_segment = MagicMock()
        service._get_or_create_segment = AsyncMock(return_value=mock_segment)
        service._calculate_segment_memberships = AsyncMock(return_value=10)
        
        segments = await service.auto_segment_business(business_id, force_recalculation=True)
        
        # Should still create new segments (force recalculation)
        assert len(segments) == len(SegmentationService.DEFAULT_SEGMENTS)


# ============================================================================
# recalculate_customer_rfm Tests
# ============================================================================

class TestRecalculateCustomerRFM:
    """Tests for recalculate_customer_rfm method."""

    @pytest.mark.asyncio
    async def test_recalculate_rfm_success(self, mock_db):
        """Test successful RFM recalculation."""
        service = SegmentationService(db=mock_db)
        customer_id = uuid4()
        
        # Mock stats query result
        stats_result = MagicMock()
        stats_result.total_orders = 10
        stats_result.total_revenue = 15000.0
        stats_result.avg_order_value = 1500.0
        stats_result.last_order_at = datetime.utcnow()
        stats_result.first_order_at = datetime.utcnow() - timedelta(days=100)
        stats_result.total_discount = 500.0
        
        # Mock execute to return stats
        mock_result = MagicMock()
        mock_result.one = MagicMock(return_value=stats_result)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        # Mock customer retrieval
        mock_customer = MagicMock()
        mock_customer.total_orders = 0
        mock_customer.total_revenue = 0
        mock_customer.discount_usage_rate = 0
        mock_db.get = AsyncMock(return_value=mock_customer)
        
        await service.recalculate_customer_rfm(customer_id)
        
        # Verify customer was updated
        assert mock_customer.total_orders == 10
        assert mock_customer.total_revenue == 15000.0
        mock_db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_recalculate_rfm_no_orders(self, mock_db):
        """Test RFM recalculation with no orders."""
        service = SegmentationService(db=mock_db)
        customer_id = uuid4()
        
        # Mock stats query result with no orders
        stats_result = MagicMock()
        stats_result.total_orders = 0
        
        mock_result = MagicMock()
        mock_result.one = MagicMock(return_value=stats_result)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        await service.recalculate_customer_rfm(customer_id)
        
        # Should return early without updating
        mock_db.get.assert_not_called()

    @pytest.mark.asyncio
    async def test_recalculate_rfm_customer_not_found(self, mock_db):
        """Test RFM recalculation when customer not found."""
        service = SegmentationService(db=mock_db)
        customer_id = uuid4()
        
        # Mock stats query result
        stats_result = MagicMock()
        stats_result.total_orders = 5
        
        mock_result = MagicMock()
        mock_result.one = MagicMock(return_value=stats_result)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        # Mock customer not found
        mock_db.get = AsyncMock(return_value=None)
        
        await service.recalculate_customer_rfm(customer_id)
        
        # Should not crash, but also not commit
        mock_db.commit.assert_not_called()


# ============================================================================
# recalculate_business_rfm Tests
# ============================================================================

class TestRecalculateBusinessRFM:
    """Tests for recalculate_business_rfm method."""

    @pytest.mark.asyncio
    async def test_recalculate_business_rfm(self, mock_db):
        """Test batch RFM recalculation for business."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        customer_id = uuid4()
        
        # Mock query to return customer IDs
        mock_result = MagicMock()
        mock_result.all = MagicMock(return_value=[(customer_id,)])
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        # Mock individual RFM recalculation
        service.recalculate_customer_rfm = AsyncMock()
        
        await service.recalculate_business_rfm(business_id)
        
        # Should call recalculate for each customer
        service.recalculate_customer_rfm.assert_called_once_with(customer_id)


# ============================================================================
# get_segment_customers Tests
# ============================================================================

class TestGetSegmentCustomers:
    """Tests for get_segment_customers method."""

    @pytest.mark.asyncio
    async def test_get_segment_customers(self, mock_db):
        """Test retrieving customers in a segment."""
        service = SegmentationService(db=mock_db)
        segment_id = uuid4()
        
        # Mock customer results
        mock_customer = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_customer]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        customers = await service.get_segment_customers(segment_id, limit=50, offset=0)
        
        assert len(customers) == 1
        assert customers[0] == mock_customer


# ============================================================================
# get_customer_segments Tests
# ============================================================================

class TestGetCustomerSegments:
    """Tests for get_customer_segments method."""

    @pytest.mark.asyncio
    async def test_get_customer_segments(self, mock_db):
        """Test retrieving segments for a customer."""
        service = SegmentationService(db=mock_db)
        customer_id = uuid4()
        
        # Mock segment results
        mock_segment = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_segment]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        segments = await service.get_customer_segments(customer_id)
        
        assert len(segments) == 1
        assert segments[0] == mock_segment


# ============================================================================
# create_manual_segment Tests
# ============================================================================

class TestCreateManualSegment:
    """Tests for create_manual_segment method."""

    @pytest.mark.asyncio
    async def test_create_manual_segment(self, mock_db):
        """Test creating custom manual segment."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        criteria = {
            "total_orders_min": 3,
            "avg_order_value_min": 500,
        }
        
        # Mock _calculate_segment_memberships
        service._calculate_segment_memberships = AsyncMock(return_value=25)
        
        segment = await service.create_manual_segment(
            business_id=business_id,
            name="Custom Segment",
            description="My custom segment",
            criteria=criteria,
        )
        
        # Verify segment was created
        assert segment.name == "Custom Segment"
        assert segment.description == "My custom segment"
        assert segment.criteria == criteria
        assert segment.segment_type == "manual"
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called()


# ============================================================================
# get_segment_analytics Tests
# ============================================================================

class TestGetSegmentAnalytics:
    """Tests for get_segment_analytics method."""

    @pytest.mark.asyncio
    async def test_get_segment_analytics(self, mock_db, sample_segment):
        """Test retrieving segment analytics."""
        service = SegmentationService(db=mock_db)
        segment_id = sample_segment["segment_id"]
        
        # Mock segment retrieval
        mock_segment = MagicMock()
        mock_segment.segment_id = segment_id
        mock_segment.name = sample_segment["name"]
        mock_segment.total_campaigns_sent = 50
        mock_segment.avg_open_rate = 0.75
        mock_segment.avg_click_rate = 0.35
        mock_segment.avg_conversion_rate = 0.15
        mock_db.get = AsyncMock(return_value=mock_segment)
        
        # Mock stats query
        stats_result = MagicMock()
        stats_result.total_customers = 100
        stats_result.total_revenue = 500000.0
        stats_result.avg_revenue = 5000.0
        stats_result.avg_aov = 1500.0
        
        mock_result = MagicMock()
        mock_result.one = MagicMock(return_value=stats_result)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        analytics = await service.get_segment_analytics(segment_id)
        
        assert analytics["segment_id"] == str(segment_id)
        assert analytics["segment_name"] == sample_segment["name"]
        assert analytics["customer_count"] == 100
        assert analytics["total_revenue"] == 500000.0
        assert "campaign_performance" in analytics

    @pytest.mark.asyncio
    async def test_get_segment_analytics_not_found(self, mock_db):
        """Test analytics for non-existent segment raises error."""
        service = SegmentationService(db=mock_db)
        segment_id = uuid4()
        
        # Mock segment not found
        mock_db.get = AsyncMock(return_value=None)
        
        with pytest.raises(ValueError) as exc_info:
            await service.get_segment_analytics(segment_id)
        
        assert "not found" in str(exc_info.value)


# ============================================================================
# _get_recent_segments Tests
# ============================================================================

class TestGetRecentSegments:
    """Tests for _get_recent_segments method."""

    @pytest.mark.asyncio
    async def test_get_recent_segments(self, mock_db):
        """Test retrieving recent segments."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock segment results
        mock_segment = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_segment]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        segments = await service._get_recent_segments(business_id)
        
        assert segments is not None
        assert len(segments) == 1

    @pytest.mark.asyncio
    async def test_get_recent_segments_none(self, mock_db):
        """Test when no recent segments exist."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock empty results
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        segments = await service._get_recent_segments(business_id)
        
        assert segments is None


# ============================================================================
# _get_or_create_segment Tests
# ============================================================================

class TestGetOrCreateSegment:
    """Tests for _get_or_create_segment method."""

    @pytest.mark.asyncio
    async def test_get_existing_segment(self, mock_db, sample_segment):
        """Test retrieving existing segment."""
        service = SegmentationService(db=mock_db)
        business_id = sample_segment["business_id"]
        segment_key = "champions"
        segment_def = SegmentationService.DEFAULT_SEGMENTS[segment_key]
        
        # Mock existing segment retrieval
        mock_existing = MagicMock()
        mock_existing.criteria = {}
        mock_existing.description = ""
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=mock_existing)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        segment = await service._get_or_create_segment(business_id, segment_key, segment_def)
        
        assert segment == mock_existing
        # Should update criteria
        assert segment.criteria == segment_def["criteria"]

    @pytest.mark.asyncio
    async def test_create_new_segment(self, mock_db, sample_segment):
        """Test creating new segment when none exists."""
        service = SegmentationService(db=mock_db)
        business_id = sample_segment["business_id"]
        segment_key = "champions"
        segment_def = SegmentationService.DEFAULT_SEGMENTS[segment_key]
        
        # Mock no existing segment
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        segment = await service._get_or_create_segment(business_id, segment_key, segment_def)
        
        assert segment.name == segment_def["name"]
        assert segment.description == segment_def["description"]
        assert segment.criteria == segment_def["criteria"]
        assert segment.segment_type == "auto"
        mock_db.add.assert_called_once()


# ============================================================================
# _calculate_segment_memberships Tests
# ============================================================================

class TestCalculateSegmentMemberships:
    """Tests for _calculate_segment_memberships method."""

    @pytest.mark.asyncio
    async def test_calculate_champions_segment(self, mock_db):
        """Test calculating Champions segment memberships."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Create Champions segment mock
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {
            "total_orders_min": 10,
            "days_since_last_order_max": 30,
            "avg_order_value_min": 1000,
        }
        
        # Mock customer query results
        customer_id = uuid4()
        mock_result = MagicMock()
        mock_result.all = MagicMock(return_value=[(customer_id,)])
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        # Mock empty current memberships
        current_result = MagicMock()
        current_result.all = MagicMock(return_value=[])
        
        # Configure execute to return different results for different queries
        async def mock_execute_side_effect(query):
            if "CustomerSegmentMembership" in str(query):
                return current_result
            return mock_result
        
        mock_db.execute = AsyncMock(side_effect=mock_execute_side_effect)
        
        count = await service._calculate_segment_memberships(business_id, segment)
        
        assert count == 1
        assert segment.customer_count == 1
        mock_db.commit.assert_called()

    @pytest.mark.asyncio
    async def test_calculate_segment_with_no_matches(self, mock_db):
        """Test segment calculation with no matching customers."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {"total_orders_min": 100}  # Very high threshold
        
        # Mock empty customer results
        mock_result = MagicMock()
        mock_result.all = MagicMock(return_value=[])
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        count = await service._calculate_segment_memberships(business_id, segment)
        
        assert count == 0
        assert segment.customer_count == 0

    @pytest.mark.asyncio
    async def test_calculate_segment_with_discount_criteria(self, mock_db):
        """Test segment with discount usage criteria."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {
            "discount_usage_rate_min": 0.6,
            "total_orders_min": 2,
        }
        
        # Mock customer query
        customer_id = uuid4()
        mock_result = MagicMock()
        mock_result.all = MagicMock(return_value=[(customer_id,)])
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        # Mock empty current memberships
        current_result = MagicMock()
        current_result.all = MagicMock(return_value=[])
        
        async def mock_execute_side_effect(query):
            if "CustomerSegmentMembership" in str(query):
                return current_result
            return mock_result
        
        mock_db.execute = AsyncMock(side_effect=mock_execute_side_effect)
        
        count = await service._calculate_segment_memberships(business_id, segment)
        
        assert count == 1

    @pytest.mark.asyncio
    async def test_calculate_segment_removes_old_members(self, mock_db):
        """Test that old segment members are removed."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {"total_orders_min": 5}
        
        # Mock new customer set
        new_customer = uuid4()
        new_result = MagicMock()
        new_result.all = MagicMock(return_value=[(new_customer,)])
        
        # Mock old customer set (different from new)
        old_customer = uuid4()
        old_result = MagicMock()
        old_result.all = MagicMock(return_value=[(old_customer,)])
        
        async def mock_execute_side_effect(query):
            if "CustomerSegmentMembership" in str(query):
                return old_result
            return new_result
        
        mock_db.execute = AsyncMock(side_effect=mock_execute_side_effect)
        
        count = await service._calculate_segment_memberships(business_id, segment)
        
        # Should have removed old customer and added new one
        assert count == 1
        assert segment.customer_count == 1


# ============================================================================
# get_segmentation_service Tests
# ============================================================================

class TestGetSegmentationService:
    """Tests for get_segmentation_service function."""

    @pytest.mark.asyncio
    async def test_get_segmentation_service(self):
        """Test get_segmentation_service yields service."""
        mock_db = AsyncMock()
        
        with patch('backend.services.segmentation_service.get_async_session') as mock_get_session:
            mock_context = AsyncMock()
            mock_context.__aenter__ = AsyncMock(return_value=mock_db)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = mock_context
            
            async for service in get_segmentation_service():
                assert isinstance(service, SegmentationService)
                assert service.db == mock_db

    @pytest.mark.asyncio
    async def test_get_segmentation_service_no_db(self):
        """Test get_segmentation_service raises when no database."""
        with patch('backend.services.segmentation_service.get_async_session') as mock_get_session:
            mock_context = AsyncMock()
            mock_context.__aenter__ = AsyncMock(return_value=None)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = mock_context
            
            with pytest.raises(Exception) as exc_info:
                async for _ in get_segmentation_service():
                    pass
            
            assert "Database session unavailable" in str(exc_info.value)


# ============================================================================
# Integration Tests
# ============================================================================

class TestSegmentationIntegration:
    """Integration tests for SegmentationService."""

    @pytest.mark.asyncio
    async def test_full_segmentation_workflow(self, mock_db):
        """Test complete segmentation workflow."""
        service = SegmentationService(db=mock_db)
        business_id = uuid4()
        
        # Mock methods to avoid complex database interactions
        service._get_recent_segments = AsyncMock(return_value=None)
        
        mock_segment = MagicMock()
        mock_segment.segment_id = uuid4()
        service._get_or_create_segment = AsyncMock(return_value=mock_segment)
        service._calculate_segment_memberships = AsyncMock(return_value=50)
        
        # Run auto-segmentation
        segments = await service.auto_segment_business(business_id)
        
        assert len(segments) == len(SegmentationService.DEFAULT_SEGMENTS)
        
        # Verify segment priorities
        segment_priorities = {
            "champions": 1,
            "loyal_customers": 2,
            "potential_loyalists": 3,
            "new_customers": 4,
            "at_risk": 5,
            "hibernating": 6,
            "price_sensitive": 7,
            "big_spenders": 8,
            "bargain_hunters": 9,
        }
        
        for key, priority in segment_priorities.items():
            assert key in SegmentationService.DEFAULT_SEGMENTS
            assert SegmentationService.DEFAULT_SEGMENTS[key]["priority"] == priority

    def test_segment_criteria_variety(self):
        """Test that different segments have different criteria."""
        segments = SegmentationService.DEFAULT_SEGMENTS
        
        # Champions should have highest order requirement
        assert segments["champions"]["criteria"]["total_orders_min"] > \
               segments["loyal_customers"]["criteria"]["total_orders_min"]
        
        # At Risk should have recency requirement
        assert "days_since_last_order_min" in segments["at_risk"]["criteria"]
        
        # Big Spenders should have AOV requirement
        assert "avg_order_value_min" in segments["big_spenders"]["criteria"]
        
        # Price Sensitive should have discount requirement
        assert "discount_usage_rate_min" in segments["price_sensitive"]["criteria"]
