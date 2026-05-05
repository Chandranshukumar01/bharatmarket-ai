"""Unit tests for Forecast Accuracy Tracker pure math functions.

Risk Score: HIGH — Core statistical accuracy metrics with zero prior coverage.
Focus: MAPE, RMSE, MAE calculations and edge cases.
"""

import math

import pytest

from apps.backend.infrastructure.prediction.forecast_tracker import (
    AccuracyMetrics,
    ForecastAccuracyTracker,
)


class TestCalculateMAPE:
    """CRITICAL: Mean Absolute Percentage Error correctness."""

    def setup_method(self):
        self.tracker = ForecastAccuracyTracker()

    def test_perfect_forecast_zero_error(self):
        """
        BEHAVIOR_ID: FORE_001
        BEHAVIOR: Identical actual and forecast yields 0% MAPE
        """
        mape = self.tracker.calculate_mape([100.0, 200.0], [100.0, 200.0])
        assert mape == 0.0

    def test_known_mape_value(self):
        """
        BEHAVIOR_ID: FORE_002
        BEHAVIOR: Known values produce correct MAPE
        """
        actual = [100.0, 200.0, 300.0]
        forecast = [110.0, 190.0, 330.0]
        mape = self.tracker.calculate_mape(actual, forecast)
        assert mape == pytest.approx(8.333, rel=0.01)

    def test_50_percent_underprediction(self):
        """
        BEHAVIOR_ID: FORE_003
        BEHAVIOR: 50% underprediction on all values
        """
        mape = self.tracker.calculate_mape([100.0, 200.0], [50.0, 100.0])
        assert mape == pytest.approx(50.0, rel=0.01)

    def test_empty_lists_returns_infinity(self):
        """
        BEHAVIOR_ID: FORE_004
        BEHAVIOR: Empty inputs return infinity
        """
        assert self.tracker.calculate_mape([], []) == float("inf")


class TestCalculateRMSE:
    """CRITICAL: Root Mean Square Error correctness."""

    def setup_method(self):
        self.tracker = ForecastAccuracyTracker()

    def test_perfect_forecast_zero_rmse(self):
        """
        BEHAVIOR_ID: FORE_005
        BEHAVIOR: Identical values yield 0 RMSE
        """
        assert self.tracker.calculate_rmse([100.0, 200.0], [100.0, 200.0]) == 0.0

    def test_known_rmse_value(self):
        """
        BEHAVIOR_ID: FORE_006
        BEHAVIOR: Known values produce correct RMSE
        """
        actual = [100.0, 200.0]
        forecast = [110.0, 220.0]
        rmse = self.tracker.calculate_rmse(actual, forecast)
        assert rmse == pytest.approx(math.sqrt(250), rel=0.01)

    def test_empty_lists_returns_infinity(self):
        """
        BEHAVIOR_ID: FORE_007
        BEHAVIOR: Empty inputs return infinity
        """
        assert self.tracker.calculate_rmse([], []) == float("inf")


class TestCalculateMAE:
    """HIGH: Mean Absolute Error correctness."""

    def setup_method(self):
        self.tracker = ForecastAccuracyTracker()

    def test_perfect_forecast_zero_mae(self):
        """
        BEHAVIOR_ID: FORE_008
        BEHAVIOR: Identical values yield 0 MAE
        """
        assert self.tracker.calculate_mae([100.0, 200.0], [100.0, 200.0]) == 0.0

    def test_known_mae_value(self):
        """
        BEHAVIOR_ID: FORE_009
        BEHAVIOR: Known values produce correct MAE
        """
        actual = [100.0, 200.0, 300.0]
        forecast = [110.0, 190.0, 330.0]
        mae = self.tracker.calculate_mae(actual, forecast)
        assert mae == pytest.approx(16.667, rel=0.01)

    def test_symmetric_errors(self):
        """
        BEHAVIOR_ID: FORE_010
        BEHAVIOR: Over and under predictions of same magnitude yield same MAE
        """
        assert self.tracker.calculate_mae([100.0], [120.0]) == self.tracker.calculate_mae(
            [100.0], [80.0]
        )

    def test_empty_lists_returns_infinity(self):
        """EDGE: Empty inputs return infinity, not 0.0."""
        assert self.tracker.calculate_mae([], []) == float("inf")


class TestSchemaModels:
    """MEDIUM: Dataclass schemas must be constructible."""

    def test_accuracy_metrics_schema(self):
        """MEDIUM: AccuracyMetrics dataclass is well-formed."""
        m = AccuracyMetrics(
            mape=5.2,
            rmse=12.5,
            mae=8.0,
            directional_accuracy=75.0,
            calibration_lift=15.0,
            samples=100,
        )
        assert m.mape == 5.2
        assert m.samples == 100

    def test_min_samples_configurable(self):
        """MEDIUM: Tracker min_samples_for_report is configurable."""
        assert ForecastAccuracyTracker(min_samples_for_report=10).min_samples_for_report == 10

    def test_default_min_samples_is_five(self):
        """MEDIUM: Default min_samples_for_report is 5."""
        assert ForecastAccuracyTracker().min_samples_for_report == 5
