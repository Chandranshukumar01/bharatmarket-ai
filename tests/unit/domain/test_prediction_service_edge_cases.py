"""Industrial test suite for backend/domain/prediction/service.py

Focus: Unique edge-case behavior not covered by domain/prediction/test_service.py.
Every test kills at least 1 cataloged mutation.

Removed (covered by domain/prediction/test_service.py::TestPS01To05RatingBoundaries):
  - TestStrengthFromRatingBoundaries (all parametrized + named variants)
"""

import pytest
from unittest.mock import patch

from apps.backend.domain.prediction.service import (
    _strength_from_rating,
    _coerce_peak_window,
    _estimated_window_days,
    PredictionService,
)


# ============================================================================
# PS06-PS08: Equivalence Partitioning — Peak Window Coercion
# Kills: M-PS2 (type handling errors), M-PS3 (empty list handling)
# NOTE: Non-list coercion is covered in comprehensive; UNIQUE tests here:
#   - object identity preservation for valid lists
#   - empty list stays empty
#   - nested list passthrough
# ============================================================================
class TestCoercePeakWindow:
    """[PS06-PS08] _coerce_peak_window equivalence classes."""

    def test_valid_list_returns_unchanged(self):
        """[PS06] Valid list → returned as SAME object (identity)."""
        input_val = [1, 2, 3, 4, 5]
        result = _coerce_peak_window(input_val)
        assert result == [1, 2, 3, 4, 5]
        assert result is input_val  # Identity check — unique vs other test files

    def test_empty_list_returns_empty(self):
        """[PS06] Empty list → empty list."""
        assert _coerce_peak_window([]) == []

    def test_none_returns_empty_list(self):
        """[PS07] None → empty list."""
        assert _coerce_peak_window(None) == []

    def test_non_list_returns_empty(self):
        """[PS07] Non-list types → empty list."""
        assert _coerce_peak_window("string") == []
        assert _coerce_peak_window(123) == []
        assert _coerce_peak_window({"key": "value"}) == []
        assert _coerce_peak_window(set([1, 2, 3])) == []

    def test_nested_list_returns_unchanged(self):
        """[PS08] Nested list → returned as-is."""
        input_val = [[1, 2], [3, 4]]
        result = _coerce_peak_window(input_val)
        assert result == [[1, 2], [3, 4]]


# ============================================================================
# PS09-PS14: Boundary Testing — Window Days Calculation
# Kills: M-PS4 (window calculation errors), M-PS5 (negative window)
# ============================================================================
class TestEstimatedWindowDays:
    """[PS09-PS14] _estimated_window_days boundary testing."""

    def test_empty_list_returns_default_7(self):
        assert _estimated_window_days([]) == 7

    def test_single_element_returns_default_7(self):
        assert _estimated_window_days([1]) == 7

    def test_two_elements_calculates_difference(self):
        assert _estimated_window_days([1, 5]) == 5  # |5-1| + 1 = 5
        assert _estimated_window_days([5, 1]) == 5  # abs value

    def test_negative_numbers_handled(self):
        assert _estimated_window_days([-5, -1]) == 5
        assert _estimated_window_days([-1, -5]) == 5

    def test_mixed_positive_negative(self):
        assert _estimated_window_days([-3, 3]) == 7  # |3-(-3)| + 1 = 7

    def test_floats_truncated_to_int(self):
        result = _estimated_window_days([1.5, 5.7])
        assert isinstance(result, int)
        assert result >= 1

    def test_minimum_1_day(self):
        assert _estimated_window_days([5, 5]) == 1

    def test_more_than_two_elements_uses_first_two(self):
        assert _estimated_window_days([1, 5, 10, 20]) == 5


# ============================================================================
# PS15-PS19: Property-Based Testing — Window Calculation Properties
# Kills: M-PS6 (non-commutative bug), M-PS7 (zero handling)
# ============================================================================
class TestWindowDaysProperties:
    """[PS15-PS19] _estimated_window_days properties."""

    def test_commutative_property(self):
        assert _estimated_window_days([1, 5]) == _estimated_window_days([5, 1])
        assert _estimated_window_days([2, 8]) == _estimated_window_days([8, 2])

    def test_always_positive_result(self):
        for window in [[1, 2], [5, 5], [-5, -2], [0, 100], [-10, 10]]:
            assert _estimated_window_days(window) >= 1

    def test_result_is_integer(self):
        assert isinstance(_estimated_window_days([1.5, 4.5]), int)

    def test_large_window_calculations(self):
        assert _estimated_window_days([1, 365]) == 365
        assert _estimated_window_days([0, 1000]) == 1001

    def test_invalid_types_default_to_7(self):
        """[UNIQUE] Invalid element types → default 7."""
        assert _estimated_window_days(["a", "b"]) == 7
        assert _estimated_window_days([None, None]) == 7


# ============================================================================
# PS20-PS24: Contract Testing — PredictionService class API
# Kills: M-PS8 (API contract violations)
# ============================================================================
class TestPredictionServiceContract:
    """[PS20-PS24] PredictionService API contract."""

    @pytest.mark.anyio
    async def test_predict_returns_dict_with_required_keys(self):
        service = PredictionService()
        with patch(
            "backend.domain.prediction.service.predict_festival_sales"
        ) as mock_predict:
            mock_predict.return_value = {
                "prediction": {
                    "expected_uplift_percent": 50.0,
                    "confidence": 0.85,
                    "peak_days": [1, 2, 3],
                    "expected_revenue": {
                        "normal_period": 1000,
                        "festival_period": 1500,
                    },
                },
                "factors": {},
                "comparison": {},
                "confidence": 0.85,
                "model_used": "rule_based",
            }
            result = await service.predict(
                city="delhi",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=1000.0,
            )
        for key in ["prediction", "factors", "comparison", "confidence", "model_used"]:
            assert key in result

    def test_strength_values_are_valid_enum(self):
        valid_strengths = {"unknown", "very_high", "high", "medium", "low"}
        for rating in [None, 1, 2, 3, 4, 5, 2.5, 3.5, 4.5]:
            assert _strength_from_rating(rating) in valid_strengths


# ============================================================================
# PS25-PS28: Chaos Testing — Input Resilience
# Kills: M-PS9 (resilience failures), M-PS10 (exception leaks)
# ============================================================================
class TestInputResilience:
    """[PS25-PS28] Resilience against malformed inputs."""

    def test_extremely_large_rating_handled(self):
        assert _strength_from_rating(1000000) == "very_high"
        assert _strength_from_rating(float("inf")) == "very_high"

    def test_extremely_small_rating_handled(self):
        assert _strength_from_rating(-1000000) == "low"
        assert _strength_from_rating(float("-inf")) == "low"

    def test_window_with_float_infinity(self):
        """[UNIQUE] Window with infinity → handled gracefully (no crash)."""
        result = _estimated_window_days([0, float("inf")])
        assert isinstance(result, int)

    def test_window_with_nan(self):
        """[UNIQUE] Window with NaN → defaults to 7."""
        result = _estimated_window_days([0, float("nan")])
        assert result == 7
