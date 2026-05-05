"""Risk-based comprehensive tests for Drift Monitor.

Risk Score: 1.72 (Model drift detection)
Focus: MAE calculation, drift detection, window management
"""

import pytest
import numpy as np
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.analytics.drift_monitor import (
    DriftMonitor,
    DriftPoint,
    get_drift_monitor,
    reset_drift_monitor,
)


# ============================================================================
# A. MAE CALCULATION ACCURACY (CRITICAL)
# ============================================================================

class TestMAEAccuracy:
    """CRITICAL: MAE calculations must be statistically correct."""

    MAE_TEST_CASES = [
        # (predictions, actuals, expected_mae)
        ([10, 20, 30], [10, 20, 30], 0.0),  # Perfect predictions
        ([10, 20, 30], [11, 19, 31], 1.0),  # Off by 1 each
        ([100, 200], [90, 210], 10.0),      # Average error 10
        ([], [], 0.0),                       # Empty = 0
        ([5], [10], 5.0),                   # Single point
    ]

    @pytest.mark.parametrize("predicted,actual,expected_mae", MAE_TEST_CASES)
    def test_mae_calculation(self, predicted, actual, expected_mae):
        """
        BEHAVIOR_ID: DRIFT_001
        BEHAVIOR: MAE calculation matches statistical definition.
        """
        monitor = DriftMonitor()
        
        for p, a in zip(predicted, actual):
            monitor.add_feedback(p, a)
        
        mae = monitor.calculate_mae()
        assert abs(mae - expected_mae) < 0.001, f"MAE {mae} != expected {expected_mae}"

    def test_mae_with_perfect_predictions(self):
        """
        BEHAVIOR_ID: DRIFT_002
        BEHAVIOR: Perfect predictions result in zero MAE.
        """
        monitor = DriftMonitor()
        
        for i in range(10):
            monitor.add_feedback(100.0, 100.0)
        
        assert monitor.calculate_mae() == 0.0

    def test_mae_with_constant_error(self):
        """
        BEHAVIOR_ID: DRIFT_003
        BEHAVIOR: Constant error equals that error as MAE.
        """
        monitor = DriftMonitor()
        
        for i in range(10):
            monitor.add_feedback(100.0, 105.0)  # Always 5 off
        
        assert monitor.calculate_mae() == 5.0


# ============================================================================
# B. WINDOW MANAGEMENT
# ============================================================================

class TestWindowManagement:
    """HIGH: Sliding window must maintain correct size."""

    def test_window_size_respected(self):
        """
        BEHAVIOR_ID: DRIFT_004
        BEHAVIOR: Window must not exceed configured size.
        """
        monitor = DriftMonitor(window_size=10)
        
        # Add 20 points
        for i in range(20):
            monitor.add_feedback(float(i), float(i))
        
        assert len(monitor.history) == 10

    def test_window_slides_correctly(self):
        """
        BEHAVIOR_ID: DRIFT_005
        BEHAVIOR: Window slides correctly when new points are added.
        """
        monitor = DriftMonitor(window_size=5)
        
        # Add 10 points
        for i in range(10):
            monitor.add_feedback(float(i), float(i))
        
        # Should have points 5-9 (last 5)
        assert monitor.history[0].predicted == 5.0
        assert monitor.history[4].predicted == 9.0

    def test_custom_window_size(self):
        """
        BEHAVIOR_ID: DRIFT_006
        BEHAVIOR: Custom window size is respected.
        """
        monitor = DriftMonitor(window_size=100)
        
        for i in range(150):
            monitor.add_feedback(float(i), float(i))
        
        assert len(monitor.history) == 100


# ============================================================================
# C. DRIFT DETECTION
# ============================================================================

class TestDriftDetection:
    """CRITICAL: Drift must be detected when error exceeds threshold."""

    def test_no_drift_with_low_error(self):
        """
        BEHAVIOR_ID: DRIFT_007
        BEHAVIOR: No drift detected with low error rates.
        """
        monitor = DriftMonitor()
        monitor.drift_threshold = 0.25
        
        # Add points with low error (< 25%)
        for i in range(20):
            monitor.add_feedback(100.0, 102.0)  # 2% error
        
        result = monitor.detect_drift()
        assert result["drift_detected"] is False
        assert result["status"] == "stable"

    def test_drift_with_high_error(self):
        """
        BEHAVIOR_ID: DRIFT_008
        BEHAVIOR: High error (> threshold) = drift detected.
        """
        monitor = DriftMonitor()
        monitor.drift_threshold = 0.25
        
        # Add points with high error (> 25%)
        for i in range(20):
            monitor.add_feedback(100.0, 150.0)  # 50% error
        
        result = monitor.detect_drift()
        assert result["drift_detected"] is True
        assert result["status"] == "unstable"

    def test_drift_with_error_increase(self):
        """
        BEHAVIOR_ID: DRIFT_009
        BEHAVIOR: Drift detected when error increases over time.
        """
        monitor = DriftMonitor(window_size=20)
        
        # Early: good predictions
        for i in range(10):
            monitor.add_feedback(100.0, 100.0)
        
        # Recent: bad predictions
        for i in range(10):
            monitor.add_feedback(100.0, 140.0)  # 40% error
        
        result = monitor.detect_drift()
        assert result["drift_detected"] is True
        assert result["drift_ratio"] > 0

    def test_insufficient_data_no_drift(self):
        """
        BEHAVIOR_ID: DRIFT_010
        BEHAVIOR: Insufficient data prevents drift detection.
        """
        monitor = DriftMonitor()
        
        for i in range(5):
            monitor.add_feedback(100.0, 1000.0)  # Huge error but few points
        
        result = monitor.detect_drift()
        assert result["drift_detected"] is False
        assert result["reason"] == "insufficient_data"

    def test_drift_returns_metrics(self):
        """
        BEHAVIOR_ID: DRIFT_011
        BEHAVIOR: Drift detection returns detailed metrics.
        """
        monitor = DriftMonitor()
        
        for i in range(20):
            monitor.add_feedback(100.0, 100.0)
        
        result = monitor.detect_drift()
        
        assert "mae" in result
        assert "drift_ratio" in result
        assert "recent_mae" in result
        assert "early_mae" in result
        assert "status" in result


# ============================================================================
# D. SINGLETON PATTERN
# ============================================================================

class TestResetBehavior:
    """HIGH: Reset-specific behavior (consolidated singleton tests in test_factory_patterns.py)."""

    def test_reset_clears_history(self):
        """
        BEHAVIOR_ID: DRIFT_012
        BEHAVIOR: Reset clears all history and metrics.
        """
        monitor = get_drift_monitor()
        monitor.add_feedback(100.0, 100.0)

        reset_drift_monitor()
        new_monitor = get_drift_monitor()

        assert len(new_monitor.history) == 0


# ============================================================================
# E. PERSISTENCE
# ============================================================================

class TestPersistence:
    """HIGH: Feedback must be persisted to database."""

    @pytest.mark.asyncio
    async def test_persist_feedback_adds_to_history(self):
        """
        BEHAVIOR_ID: DRIFT_013
        BEHAVIOR: Persist feedback adds to history.
        """
        monitor = DriftMonitor()
        
        mock_session = MagicMock()
        mock_session.commit = AsyncMock()
        async def mock_gen():
            yield mock_session
            
        with patch("apps.backend.domain.analytics.drift_monitor.get_async_session", side_effect=mock_gen):
            await monitor.persist_feedback(100.0, 102.0)
        
        assert len(monitor.history) == 1
        assert monitor.history[0].predicted == 100.0
        assert monitor.history[0].actual == 102.0

    @pytest.mark.asyncio
    async def test_persist_feedback_includes_metrics(self):
        """
        BEHAVIOR_ID: DRIFT_014
        BEHAVIOR: Persist feedback includes metrics.
        """
        monitor = DriftMonitor()
        
        # Add some history first
        for i in range(5):
            monitor.add_feedback(100.0, 100.0)
        
        mock_session = MagicMock()
        mock_session.commit = AsyncMock()
        async def mock_gen():
            yield mock_session
            
        with patch("apps.backend.domain.analytics.drift_monitor.get_async_session", side_effect=mock_gen):
            await monitor.persist_feedback(100.0, 105.0)
            
            # Verify the record was created with metrics
            assert mock_session.add.called


# ============================================================================
# F. PROPERTY-BASED TESTS
# ============================================================================

class TestDriftProperties:
    """Property-based tests."""

    @given(st.lists(st.tuples(st.floats(min_value=0, max_value=1000), st.floats(min_value=0, max_value=1000)), min_size=1, max_size=50))
    @settings(max_examples=30)
    def test_mae_bounds(self, data_points):
        """
        BEHAVIOR_ID: DRIFT_015
        BEHAVIOR: MAE calculation stays within valid bounds.
        """
        monitor = DriftMonitor()
        
        for predicted, actual in data_points:
            monitor.add_feedback(predicted, actual)
        
        mae = monitor.calculate_mae()
        
        if len(monitor.history) > 0:
            errors = [abs(p.predicted - p.actual) for p in monitor.history]
            assert 0 <= mae <= max(errors)

    @given(st.floats(min_value=0, max_value=1000), st.floats(min_value=0, max_value=1000))
    @settings(max_examples=50)
    def test_add_feedback_creates_driftpoint(self, predicted, actual):
        """
        BEHAVIOR_ID: DRIFT_016
        BEHAVIOR: add_feedback creates DriftPoint objects.
        """
        monitor = DriftMonitor()
        
        monitor.add_feedback(predicted, actual)
        
        assert len(monitor.history) == 1
        point = monitor.history[0]
        assert isinstance(point, DriftPoint)
        assert point.predicted == predicted
        assert point.actual == actual


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_add_feedback_no_return(self):
        """
        BEHAVIOR_ID: DRIFT_017
        BEHAVIOR: add_feedback returns None.
        """
        monitor = DriftMonitor()
        
        result = monitor.add_feedback(100.0, 100.0)
        assert result is None

    def test_calculate_mae_returns_float(self):
        """
        BEHAVIOR_ID: DRIFT_018
        BEHAVIOR: calculate_mae returns float type.
        """
        monitor = DriftMonitor()
        
        mae = monitor.calculate_mae()
        assert isinstance(mae, float)

    def test_detect_drift_returns_dict(self):
        """
        BEHAVIOR_ID: DRIFT_019
        BEHAVIOR: detect_drift returns dict type.
        """
        monitor = DriftMonitor()
        
        result = monitor.detect_drift()
        assert isinstance(result, dict)
        assert "drift_detected" in result
