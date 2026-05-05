"""Tests for RFM Monetary scoring behavior.

BEHAVIOR: Monetary (revenue/average order value) calculation
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock
from datetime import datetime, UTC, timedelta


class TestRFMMonetaryScoring:
    """Monetary component of RFM calculation."""

    @pytest.mark.asyncio
    async def test_rfm_monetary__high_value__records_revenue_and_aov(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_058
        SEG_MON_001: High value customer revenue and AOV recorded."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 10
        mock_stats.total_revenue = 10000.0
        mock_stats.avg_order_value = 1000.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=5)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=100)
        mock_stats.total_discount = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_async_db.get.return_value = mock_customer
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        assert mock_customer.total_revenue == 10000.0
        assert mock_customer.avg_order_value == 1000.0

    @pytest.mark.asyncio
    async def test_rfm_monetary__discount_usage__calculates_discount_rate(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_059
        SEG_MON_002: Discount usage rate calculated from revenue."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 10
        mock_stats.total_revenue = 5000.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=5)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=100)
        mock_stats.total_discount = 500.0  # 10% discount rate
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_customer.discount_usage_rate = 0.0
        mock_async_db.get.return_value = mock_customer
        
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # 500 / 5000 = 0.1
        assert mock_customer.discount_usage_rate == 0.1

    @pytest.mark.asyncio
    async def test_rfm_monetary__zero_revenue__handles_gracefully(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_060
        SEG_MON_003: Zero revenue handled without division error."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        mock_stats = MagicMock()
        mock_stats.total_orders = 0
        mock_stats.total_revenue = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        # Should not raise exception
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # No commit for zero revenue
        mock_async_db.commit.assert_not_called()
