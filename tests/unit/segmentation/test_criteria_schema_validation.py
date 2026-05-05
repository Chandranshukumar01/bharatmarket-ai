"""Tests for segment criteria schema validation.

BEHAVIOR: Criteria structure and operator validation
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit


class TestCriteriaStructure:
    """Valid criteria structure validation."""

    def test_criteria__all_segments__have_valid_operators(self, segmentation_service_factory):
        """
        BEHAVIOR_ID: SEG_038
        BEHAVIOR: BEHAVIOR_ID: SEG_023
        """
        service = segmentation_service_factory()

        valid_operators = {
            "total_orders_min",
            "total_orders_max",
            "total_orders_exact",
            "days_since_last_order_min",
            "days_since_last_order_max",
            "days_since_first_order_max",
            "avg_order_value_min",
            "avg_order_value_max",
            "discount_usage_rate_min",
            "city_tier",
            "languages",
        }

        for segment_key, segment_def in service.DEFAULT_SEGMENTS.items():
            criteria = segment_def["criteria"]
            for operator in criteria.keys():
                assert (
                    operator in valid_operators
                ), f"Segment {segment_key} has invalid operator: {operator}"


class TestPrioritySchema:
    """Priority field validation."""

    def test_priorities__all_segments__unique_values(self, segmentation_service_factory):
        """
        BEHAVIOR_ID: SEG_039
        BEHAVIOR: BEHAVIOR_ID: SEG_024
        """
        service = segmentation_service_factory()

        priorities = [seg["priority"] for seg in service.DEFAULT_SEGMENTS.values()]

        assert len(priorities) == len(set(priorities)), "Duplicate priorities found"
        assert all(1 <= p <= 9 for p in priorities), "Priority out of range (1-9)"

    def test_champions__priority_one__highest(self, segmentation_service_factory):
        """
        BEHAVIOR_ID: SEG_040
        BEHAVIOR: BEHAVIOR_ID: SEG_025
        """
        service = segmentation_service_factory()

        champions = service.DEFAULT_SEGMENTS["champions"]
        assert champions["priority"] == 1


class TestSegmentNameSchema:
    """Segment name field validation."""

    def test_names__all_segments__non_empty_string(self, segmentation_service_factory):
        """
        BEHAVIOR_ID: SEG_041
        BEHAVIOR: BEHAVIOR_ID: SEG_026
        """
        service = segmentation_service_factory()

        for segment_key, segment_def in service.DEFAULT_SEGMENTS.items():
            assert "name" in segment_def
            assert isinstance(segment_def["name"], str)
            assert len(segment_def["name"]) > 0, f"{segment_key} has empty name"

    def test_keys__all_lowercase__snake_case(self, segmentation_service_factory):
        """
        BEHAVIOR_ID: SEG_042
        BEHAVIOR: BEHAVIOR_ID: SEG_027
        """
        service = segmentation_service_factory()

        for segment_key in service.DEFAULT_SEGMENTS.keys():
            assert segment_key.islower() or "_" in segment_key
            assert " " not in segment_key, f"{segment_key} contains space"
