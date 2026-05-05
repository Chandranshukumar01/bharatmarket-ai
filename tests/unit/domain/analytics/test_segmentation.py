"""
Unit Tests: Segmentation Service - Customer RFM segmentation

Tests for SegmentationService with mocked SQLAlchemy.
NOTE: Complex async SQLAlchemy operations limit full testability.

BEHAVIORS COVERED:
- segmentation/segment_definitions
- segmentation/default_segments_exist
- segmentation/priority_ordering
- segmentation/criteria_structure
"""

from unittest import mock

import pytest


class TestSegmentationServiceUnit:
    """Unit tests with mocked database."""

    @pytest.fixture
    def mock_db(self):
        """Create mocked AsyncSession."""
        return mock.AsyncMock()

    @pytest.fixture
    def service(self, mock_db):
        """Create SegmentationService with mocked database."""
        from apps.backend.services.segmentation_service import SegmentationService

        return SegmentationService(mock_db)

    # ==========================================================================
    # SEGMENT DEFINITIONS TESTS
    # ==========================================================================

    def test_default_segments_defined(self, service):
        """
        BEHAVIOR_ID: SEGMENT_001
        BEHAVIOR: All default segments are properly defined.
        """
        segments = service.DEFAULT_SEGMENTS

        expected_segments = [
            "champions",
            "loyal_customers",
            "potential_loyalists",
            "new_customers",
            "at_risk",
            "hibernating",
            "price_sensitive",
            "big_spenders",
            "bargain_hunters",
        ]

        for seg in expected_segments:
            assert seg in segments, f"Segment {seg} not defined"

    def test_segment_structure(self, service):
        """
        BEHAVIOR_ID: SEGMENT_002
        BEHAVIOR: Each segment has required fields.
        """
        for key, segment in service.DEFAULT_SEGMENTS.items():
            assert "name" in segment, f"{key}: missing name"
            assert "description" in segment, f"{key}: missing description"
            assert "criteria" in segment, f"{key}: missing criteria"
            assert "priority" in segment, f"{key}: missing priority"

            assert isinstance(segment["name"], str)
            assert isinstance(segment["description"], str)
            assert isinstance(segment["criteria"], dict)
            assert isinstance(segment["priority"], int)

    def test_segment_priorities_unique(self, service):
        """
        BEHAVIOR_ID: SEGMENT_003
        BEHAVIOR: Each segment has unique priority.
        """
        priorities = [s["priority"] for s in service.DEFAULT_SEGMENTS.values()]
        assert len(priorities) == len(set(priorities)), "Duplicate priorities found"

    def test_segment_priorities_ordered(self, service):
        """
        BEHAVIOR_ID: SEGMENT_004
        BEHAVIOR: Priorities are sequential starting from 1.
        """
        priorities = sorted([s["priority"] for s in service.DEFAULT_SEGMENTS.values()])
        expected = list(range(1, len(priorities) + 1))
        assert priorities == expected, f"Expected {expected}, got {priorities}"

    # ==========================================================================
    # CHAMPIONS SEGMENT TESTS
    # ==========================================================================

    def test_champions_criteria(self, service):
        """
        BEHAVIOR_ID: SEGMENT_005
        BEHAVIOR: Champions segment has correct criteria.
        """
        champions = service.DEFAULT_SEGMENTS["champions"]

        assert champions["priority"] == 1
        assert champions["criteria"]["total_orders_min"] == 10
        assert champions["criteria"]["days_since_last_order_max"] == 30
        assert champions["criteria"]["avg_order_value_min"] == 1000

    # ==========================================================================
    # LOYAL CUSTOMERS SEGMENT TESTS
    # ==========================================================================

    def test_loyal_customers_criteria(self, service):
        """
        BEHAVIOR_ID: SEGMENT_006
        BEHAVIOR: Loyal Customers segment has correct criteria.
        """
        loyal = service.DEFAULT_SEGMENTS["loyal_customers"]

        assert loyal["priority"] == 2
        assert loyal["criteria"]["total_orders_min"] == 5
        assert loyal["criteria"]["days_since_last_order_max"] == 60
        assert loyal["criteria"]["avg_order_value_min"] == 500

    # ==========================================================================
    # NEW CUSTOMERS SEGMENT TESTS
    # ==========================================================================

    def test_new_customers_criteria(self, service):
        """
        BEHAVIOR_ID: SEGMENT_007
        BEHAVIOR: New Customers segment has correct criteria.
        """
        new = service.DEFAULT_SEGMENTS["new_customers"]

        assert new["priority"] == 4
        assert new["criteria"]["total_orders_exact"] == 1
        assert new["criteria"]["days_since_first_order_max"] == 30

    # ==========================================================================
    # AT RISK SEGMENT TESTS
    # ==========================================================================

    def test_at_risk_criteria(self, service):
        """
        BEHAVIOR_ID: SEGMENT_008
        BEHAVIOR: At Risk segment has correct criteria.
        """
        at_risk = service.DEFAULT_SEGMENTS["at_risk"]

        assert at_risk["priority"] == 5
        assert at_risk["criteria"]["total_orders_min"] == 3
        assert at_risk["criteria"]["days_since_last_order_min"] == 60
        assert at_risk["criteria"]["days_since_last_order_max"] == 90

    # ==========================================================================
    # BIG SPENDERS SEGMENT TESTS
    # ==========================================================================

    def test_big_spenders_criteria(self, service):
        """Big Spenders segment has correct criteria."""
        big = service.DEFAULT_SEGMENTS["big_spenders"]

        assert big["priority"] == 8
        assert big["criteria"]["avg_order_value_min"] == 2000
        assert big["criteria"]["total_orders_min"] == 2

    # ==========================================================================
    # SERVICE INITIALIZATION TESTS
    # ==========================================================================

    def test_service_initialization(self, mock_db):
        """SegmentationService initializes with database."""
        from backend.domain.analytics.segmentation import SegmentationService

        service = SegmentationService(mock_db)

        assert service.db is mock_db

    # ==========================================================================
    # SEGMENT DESCRIPTIONS TESTS
    # ==========================================================================

    def test_segment_descriptions_meaningful(self, service):
        """All segments have meaningful descriptions."""
        for key, segment in service.DEFAULT_SEGMENTS.items():
            desc = segment["description"]
            assert len(desc) > 10, f"{key}: description too short"
            assert len(desc) < 200, f"{key}: description too long"

    # ==========================================================================
    # CRITERIA RANGES TESTS
    # ==========================================================================

    def test_criteria_ranges_logical(self, service):
        """Criteria ranges are logically consistent."""
        # At Risk should have min < max for days
        at_risk = service.DEFAULT_SEGMENTS["at_risk"]
        assert (
            at_risk["criteria"]["days_since_last_order_min"]
            < at_risk["criteria"]["days_since_last_order_max"]
        )

        # Hibernating should have higher min than At Risk max
        hibernating = service.DEFAULT_SEGMENTS["hibernating"]
        assert (
            hibernating["criteria"]["days_since_last_order_min"]
            >= at_risk["criteria"]["days_since_last_order_max"]
        )
