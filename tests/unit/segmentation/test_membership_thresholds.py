"""Tests for segment membership threshold boundaries.

BEHAVIOR: Criteria thresholds with parametrization
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit


class TestOrderCountThresholds:
    """Order count boundary parametrization."""

    @pytest.mark.parametrize(
        "orders,expected_segment",
        [
            (1, "new_customers"),
            (2, "potential_loyalists"),
            (4, "potential_loyalists"),
            (5, "loyal_customers"),
            (9, "loyal_customers"),
            (10, "champions"),
            (100, "champions"),
        ],
    )
    def test_order_boundary__various_counts__matches_expected_segment(
        self, segmentation_service_factory, orders, expected_segment
    ):
        """
        BEHAVIOR_ID: SEG_043
        BEHAVIOR: BEHAVIOR_ID: SEG_028
        """
        service = segmentation_service_factory()
        segment_def = service.DEFAULT_SEGMENTS.get(expected_segment)

        assert segment_def is not None
        criteria = segment_def["criteria"]

        if "total_orders_exact" in criteria:
            assert orders == criteria["total_orders_exact"]
        if "total_orders_min" in criteria:
            assert orders >= criteria["total_orders_min"]
        if "total_orders_max" in criteria:
            assert orders <= criteria["total_orders_max"]


class TestRecencyThresholds:
    """Recency (days since last order) boundary parametrization."""

    @pytest.mark.parametrize(
        "days,segment_type",
        [
            (5, "recent"),
            (30, "champions"),
            (31, "loyal"),
            (60, "at_risk_min"),
            (90, "at_risk_max"),
            (91, "hibernating"),
            (365, "hibernating"),
        ],
    )
    def test_recency_boundary__various_days__matches_criteria(
        self, segmentation_service_factory, days, segment_type
    ):
        """
        BEHAVIOR_ID: SEG_044
        BEHAVIOR: BEHAVIOR_ID: SEG_029
        """
        service = segmentation_service_factory()

        if segment_type == "champions":
            criteria = service.DEFAULT_SEGMENTS["champions"]["criteria"]
            assert days <= criteria["days_since_last_order_max"]
        elif segment_type == "at_risk_min":
            criteria = service.DEFAULT_SEGMENTS["at_risk"]["criteria"]
            assert days >= criteria["days_since_last_order_min"]
        elif segment_type == "at_risk_max":
            criteria = service.DEFAULT_SEGMENTS["at_risk"]["criteria"]
            assert days <= criteria["days_since_last_order_max"]
        elif segment_type == "hibernating":
            criteria = service.DEFAULT_SEGMENTS["hibernating"]["criteria"]
            assert days >= criteria["days_since_last_order_min"]


class TestMonetaryThresholds:
    """Average Order Value boundary parametrization."""

    @pytest.mark.parametrize(
        "aov,segment_type",
        [
            (499, "price_sensitive"),
            (500, "loyal_min"),
            (1000, "champion_min"),
            (1999, "regular"),
            (2000, "big_spender_min"),
        ],
    )
    def test_aov_boundary__various_values__matches_criteria(
        self, segmentation_service_factory, aov, segment_type
    ):
        """
        BEHAVIOR_ID: SEG_045
        BEHAVIOR: BEHAVIOR_ID: SEG_030
        """
        service = segmentation_service_factory()

        if segment_type == "price_sensitive":
            criteria = service.DEFAULT_SEGMENTS["price_sensitive"]["criteria"]
            assert aov <= criteria["avg_order_value_max"]
        elif segment_type == "loyal_min":
            criteria = service.DEFAULT_SEGMENTS["loyal_customers"]["criteria"]
            assert aov >= criteria["avg_order_value_min"]
        elif segment_type == "champion_min":
            criteria = service.DEFAULT_SEGMENTS["champions"]["criteria"]
            assert aov >= criteria["avg_order_value_min"]
        elif segment_type == "big_spender_min":
            criteria = service.DEFAULT_SEGMENTS["big_spenders"]["criteria"]
            assert aov >= criteria["avg_order_value_min"]
