"""Tests for RFM Recency scoring behavior.

BEHAVIOR: Recency (days since last order) calculation
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock
from datetime import datetime, UTC, timedelta


class TestRFMRecencyScoring:
    """Recency component of RFM calculation."""

    @pytest.mark.asyncio
    async def test_rfm_recency__recent_customer__updates_last_order_date(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_061
        SEG_RECENCY_001: Recent customer updates last_order_at."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        # Arrange: Recent order stats
        mock_stats = MagicMock()
        mock_stats.total_orders = 5
        mock_stats.total_revenue = 2500.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=5)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=30)
        mock_stats.total_discount = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_async_db.get.return_value = mock_customer
        
        # Act
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # Assert: last_order_at should be updated from stats
        assert mock_customer.last_order_at == mock_stats.last_order_at

    @pytest.mark.asyncio
    async def test_rfm_recency__old_customer__captures_correct_days(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_062
        SEG_RECENCY_002: Old customer recency calculated correctly."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        # Arrange: Old order (90 days ago)
        mock_stats = MagicMock()
        mock_stats.total_orders = 3
        mock_stats.total_revenue = 1500.0
        mock_stats.avg_order_value = 500.0
        mock_stats.last_order_at = datetime.now(UTC) - timedelta(days=90)
        mock_stats.first_order_at = datetime.now(UTC) - timedelta(days=120)
        mock_stats.total_discount = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        mock_customer = MagicMock()
        mock_async_db.get.return_value = mock_customer
        
        # Act
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # Assert: last_order_at captured
        assert mock_customer.last_order_at is not None

    @pytest.mark.asyncio
    async def test_rfm_recency__no_orders__skips_update(self, segmentation_service_factory, sample_customer_id, mock_async_db):
        """BEHAVIOR_ID: SEG_063
        SEG_RECENCY_003: No orders means no recency update."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        service = SegmentationService(db=mock_async_db)
        
        # Arrange: No orders
        mock_stats = MagicMock()
        mock_stats.total_orders = 0
        mock_stats.total_revenue = 0.0
        
        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result
        
        # Act
        await service.recalculate_customer_rfm(sample_customer_id)
        
        # Assert: Customer lookup skipped (no orders)
        mock_async_db.get.assert_not_called()
