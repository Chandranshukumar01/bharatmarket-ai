"""Tests for prediction helper functions.

BEHAVIOR: _strength_from_rating, _coerce_peak_window, _estimated_window_days
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest
import math


class TestStrengthFromRating:
    """Rating to strength conversion."""

    def test_none_rating_returns_unknown(self):
        """
        BEHAVIOR_ID: PRED_023
        BEHAVIOR: BEHAVIOR_ID: PRED_012
        """
        from apps.backend.domain.prediction.service import _strength_from_rating

        assert _strength_from_rating(None) == "unknown"

    def test_high_rating_returns_very_high(self):
        """
        BEHAVIOR_ID: PRED_024
        BEHAVIOR: BEHAVIOR_ID: PRED_013
        """
        from apps.backend.domain.prediction.service import _strength_from_rating

        assert _strength_from_rating(5) == "very_high"
        assert _strength_from_rating(9) == "very_high"

    def test_medium_high_rating_returns_high(self):
        """
        BEHAVIOR_ID: PRED_025
        BEHAVIOR: BEHAVIOR_ID: PRED_014
        """
        from apps.backend.domain.prediction.service import _strength_from_rating

        assert _strength_from_rating(4) == "high"

    def test_medium_rating_returns_medium(self):
        """
        BEHAVIOR_ID: PRED_026
        BEHAVIOR: BEHAVIOR_ID: PRED_015
        """
        from apps.backend.domain.prediction.service import _strength_from_rating

        assert _strength_from_rating(3) == "medium"

    def test_low_rating_returns_low(self):
        """
        BEHAVIOR_ID: PRED_027
        BEHAVIOR: BEHAVIOR_ID: PRED_016
        """
        from apps.backend.domain.prediction.service import _strength_from_rating

        assert _strength_from_rating(2) == "low"
        assert _strength_from_rating(1) == "low"
        assert _strength_from_rating(0) == "low"


class TestCoercePeakWindow:
    """Peak window normalization."""

    def test_valid_list_returned_unchanged(self):
        """
        BEHAVIOR_ID: PRED_028
        BEHAVIOR: BEHAVIOR_ID: PRED_017
        """
        from apps.backend.domain.prediction.service import _coerce_peak_window

        valid_window = [("diwali", 7), ("eidi", 5)]
        assert _coerce_peak_window(valid_window) == valid_window

    def test_non_list_returns_empty_list(self):
        """
        BEHAVIOR_ID: PRED_029
        BEHAVIOR: BEHAVIOR_ID: PRED_018
        """
        from apps.backend.domain.prediction.service import _coerce_peak_window

        assert _coerce_peak_window("string") == []
        assert _coerce_peak_window(123) == []
        assert _coerce_peak_window(None) == []


class TestEstimatedWindowDays:
    """Window days calculation."""

    def test_valid_window_calculates_days(self):
        """
        BEHAVIOR_ID: PRED_030
        BEHAVIOR: BEHAVIOR_ID: PRED_019
        """
        from apps.backend.domain.prediction.service import _estimated_window_days

        window = [("diwali", 7), ("eidi", 5)]
        result = _estimated_window_days(window)

        assert result == 12  # 7 + 5

    def test_empty_window_returns_default(self):
        """
        BEHAVIOR_ID: PRED_031
        BEHAVIOR: BEHAVIOR_ID: PRED_020
        """
        from apps.backend.domain.prediction.service import _estimated_window_days

        assert _estimated_window_days([]) == 7

    def test_single_element_window_returns_default(self):
        """
        BEHAVIOR_ID: PRED_032
        BEHAVIOR: BEHAVIOR_ID: PRED_021
        """
        from apps.backend.domain.prediction.service import _estimated_window_days

        assert _estimated_window_days([("diwali", 7)]) == 7

    def test_nan_values_handled(self):
        """
        BEHAVIOR_ID: PRED_033
        BEHAVIOR: BEHAVIOR_ID: PRED_022
        """
        from apps.backend.domain.prediction.service import _estimated_window_days

        window = [("diwali", math.nan), ("eidi", 5)]
        result = _estimated_window_days(window)

        assert result == 7  # Falls back to default
