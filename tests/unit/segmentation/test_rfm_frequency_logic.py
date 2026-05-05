"""Tests for RFM Frequency scoring behavior.

BEHAVIOR: Frequency (total order count) calculation
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock
from datetime import datetime, UTC, timedelta


class TestRFMFrequencyScoring:
    """Frequency component of RFM calculation."""

    @pytest.mark.asyncio
    async def test_rfm_frequency__ten_orders__records_ten(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_055
        SEG_FREQ_001: 10 orders recorded correctly."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 10
        mock_stats.total_revenue = 5000.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=5)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=100)
        mock_stats.total_discount = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_async_db.get.return_value = mock_customer
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        assert mock_customer.total_orders == 10

    @pytest.mark.asyncio
    async def test_rfm_frequency__single_order__records_one(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_056
        SEG_FREQ_002: Single order customer recorded as 1."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 1
        mock_stats.total_revenue = 500.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=10)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=10)
        mock_stats.total_discount = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_async_db.get.return_value = mock_customer
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        assert mock_customer.total_orders == 1

    @pytest.mark.asyncio
    async def test_rfm_frequency__no_orders__records_zero(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_057
        SEG_FREQ_003: Zero orders means no update attempted."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 0
        mock_stats.total_revenue = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # No update attempted for zero orders
        mock_async_db.commit.assert_not_called()
