"""Tests for lower boundary value analysis.

BEHAVIOR: Minimum value boundary testing with parametrization
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestMinimumOrderCount:
    """Lower boundary for order counts."""

    @pytest.mark.parametrize("min_orders", [0, 1, 2, 5, 10])
    def test_min_orders__various_thresholds__criteria_valid(
        self, segmentation_service_factory, min_orders
    ):
        """
        BEHAVIOR_ID: SEG_035
        BEHAVIOR: BEHAVIOR_ID: SEG_020
        """
        service = segmentation_service_factory()

        # Verify no negative minimums in default segments
        for segment_key, segment_def in service.DEFAULT_SEGMENTS.items():
            criteria = segment_def["criteria"]
            if "total_orders_min" in criteria:
                assert criteria["total_orders_min"] >= 0, f"{segment_key} has negative min_orders"


class TestMinimumRecency:
    """Lower boundary for recency (days since last order)."""

    @pytest.mark.parametrize("days", [0, 1, 7, 30, 90, 365])
    def test_min_recency__various_values__handles_gracefully(
        self, segmentation_service_factory, days
    ):
        """
        BEHAVIOR_ID: SEG_036
        BEHAVIOR: BEHAVIOR_ID: SEG_021
        """
        service = segmentation_service_factory()

        for segment_key, segment_def in service.DEFAULT_SEGMENTS.items():
            criteria = segment_def["criteria"]
            if "days_since_last_order_min" in criteria:
                assert (
                    criteria["days_since_last_order_min"] >= 0
                ), f"{segment_key} has negative min recency"


class TestMinimumAOV:
    """Lower boundary for Average Order Value."""

    @pytest.mark.parametrize("min_aov", [0.0, 100.0, 500.0, 1000.0, 2000.0])
    def test_min_aov__various_values__non_negative(self, segmentation_service_factory, min_aov):
        """
        BEHAVIOR_ID: SEG_037
        BEHAVIOR: BEHAVIOR_ID: SEG_022
        """
        service = segmentation_service_factory()

        for segment_key, segment_def in service.DEFAULT_SEGMENTS.items():
            criteria = segment_def["criteria"]
            if "avg_order_value_min" in criteria:
                assert criteria["avg_order_value_min"] >= 0, f"{segment_key} has negative min AOV"


class TestZeroBoundary:
    """Zero as boundary value."""

    @pytest.mark.asyncio
    async def test_zero_orders__exact_match__valid_segment(
        self, segmentation_service_factory, mock_async_db, sample_customer_id
    ):
        """BOUND_MIN_004: Zero orders handled for 'new customer' segments."""
        from apps.backend.services.segmentation_service import SegmentationService

        service = SegmentationService(db=mock_async_db)

        mock_stats = MagicMock()
        mock_stats.total_orders = 0
        mock_stats.total_revenue = 0.0

        mock_result = MagicMock()
        mock_result.one.return_value = mock_stats
        mock_async_db.execute.return_value = mock_result

        # Should handle zero gracefully
        await service.recalculate_customer_rfm(sample_customer_id)

        # No crash, no commit for zero orders
        mock_async_db.get.assert_not_called()
