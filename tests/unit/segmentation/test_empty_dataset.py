"""Tests for empty dataset handling.

BEHAVIOR: Graceful handling when no data exists
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestEmptyCustomerData:
    """No customer data available."""

    @pytest.mark.asyncio
    async def test_empty_segment__no_customers__returns_empty_list(self, segmentation_service_factory, mock_async_db, sample_business_id):
        """BEHAVIOR_ID: SEG_046
        EMPTY_001: Empty segment returns empty list."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        from uuid import uuid4
        segment_id = uuid4()
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_async_db.execute.return_value = mock_result
        
        result = await service.get_segment_customers(segment_id)
        
        assert result == []
        assert isinstance(result, list)


class TestEmptyOrderData:
    """No order data available."""

    @pytest.mark.asyncio
    async def test_no_orders__customer_exists__skips_update(self, segmentation_service_factory, mock_async_db, sample_customer_id):
        """BEHAVIOR_ID: SEG_047
        EMPTY_002: Customer with no orders - RFM skipped."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 0
        mock_stats.total_revenue = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # No customer lookup for zero orders
        mock_async_db.get.assert_not_called()
        mock_async_db.commit.assert_not_called()


class TestEmptyBusiness:
    """No business data exists."""

    @pytest.mark.asyncio
    async def test_empty_business__auto_segment__creates_segments_no_members(self, segmentation_service_factory, mock_async_db, sample_business_id):
        """BEHAVIOR_ID: SEG_048
        EMPTY_003: Auto-segment empty business creates segments without members."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        # Mock: No existing segments
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_async_db.execute.return_value = mock_result
        
        segments = await service.auto_segment_business(sample_business_id)
        
        # Should create segment definitions
        assert len(segments) == 9
