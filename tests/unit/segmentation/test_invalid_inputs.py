"""Tests for invalid input handling.

BEHAVIOR: Graceful handling of invalid/malformed inputs
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestInvalidCustomerId:
    """Invalid customer identifier."""

    @pytest.mark.asyncio
    async def test_invalid_customer_id__rfm_calc__raises_or_handles(self, segmentation_service_factory, mock_async_db):
        """BEHAVIOR_ID: SEG_049
        INVALID_001: Invalid customer ID handled gracefully."""
        from apps.backend.services.segmentation_service import SegmentationService
        from uuid import uuid4
        
        service = SegmentationService(db=mock_async_db)
        
        # Non-existent customer
        fake_customer_id = uuid4()
        
        # Mock stats (edge case: stats exist but customer doesn't)
        mock_stats = MagicMock()
        mock_stats.total_orders = 5
        mock_stats.total_revenue = 2500.0
        mock_stats.avg_order_value = 500.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        # Customer not found
        mock_async_db.get.return_value = None
        
        # Should not raise
        await service.recalculate_customer_rfm(fake_customer_id)
        
        # No commit for non-existent customer
        mock_async_db.commit.assert_not_called()


class TestInvalidSegmentId:
    """Invalid segment identifier."""

    @pytest.mark.asyncio
    async def test_invalid_segment_id__analytics__raises_value_error(self, segmentation_service_factory, mock_async_db):
        """BEHAVIOR_ID: SEG_050
        INVALID_002: Analytics for non-existent segment raises ValueError."""
        from apps.backend.services.segmentation_service import SegmentationService
        from uuid import uuid4
        
        service = SegmentationService(db=mock_async_db)
        
        fake_segment_id = uuid4()
        mock_async_db.get.return_value = None  # Segment not found
        
        with pytest.raises(ValueError) as exc_info:
            await service.get_segment_analytics(fake_segment_id)
        
        assert str(fake_segment_id) in str(exc_info.value)


class TestNullValues:
    """NULL/None values in data."""

    @pytest.mark.asyncio
    async def test_null_stats__rfm_calc__handles_gracefully(self, segmentation_service_factory, mock_async_db, sample_customer_id):
        """BEHAVIOR_ID: SEG_051
        INVALID_003: NULL stats handled without crash."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        # Mock None result
        mock_result = MagicMock()
        mock_result.one.return_value = None
        mock_async_db.execute.return_value = mock_result
        
        # Should not crash
        await service.recalculate_customer_rfm(sample_customer_id)
        assert True, "Handles null stats gracefully"
