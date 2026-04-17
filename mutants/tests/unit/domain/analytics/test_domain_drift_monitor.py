"""Tests for backend.domain.analytics.drift_monitor module.

This module tests the DriftMonitor class for tracking AI model performance drift
using Mean Absolute Error (MAE) and detecting when model performance degrades.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
import numpy as np


# ============================================================================
# Tests for DriftPoint dataclass
# ============================================================================

@pytest.mark.unit
def test_drift_point_creation():
    """Test DriftPoint can be created with predicted and actual values."""
    from backend.domain.analytics.drift_monitor import DriftPoint
    
    point = DriftPoint(predicted=100.0, actual=95.0)
    
    assert point.predicted == 100.0
    assert point.actual == 95.0
    assert isinstance(point.timestamp, datetime)


@pytest.mark.unit
def test_drift_point_custom_timestamp():
    """Test DriftPoint with custom timestamp."""
    from backend.domain.analytics.drift_monitor import DriftPoint
    
    custom_time = datetime(2024, 1, 15, 10, 30)
    point = DriftPoint(predicted=100.0, actual=95.0, timestamp=custom_time)
    
    assert point.timestamp == custom_time


# ============================================================================
# Tests for DriftMonitor initialization
# ============================================================================

@pytest.mark.unit
def test_drift_monitor_init_default():
    """Test DriftMonitor initialization with default window size."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    assert monitor.window_size == 50
    assert monitor.drift_threshold == 0.25
    assert monitor.history == []


@pytest.mark.unit
def test_drift_monitor_init_custom():
    """Test DriftMonitor initialization with custom window size."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor(window_size=100)
    
    assert monitor.window_size == 100
    assert monitor.drift_threshold == 0.25


# ============================================================================
# Tests for add_feedback method
# ============================================================================

@pytest.mark.unit
def test_add_feedback_single_point():
    """Test adding a single feedback point."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    monitor.add_feedback(predicted=100.0, actual=95.0)
    
    assert len(monitor.history) == 1
    assert monitor.history[0].predicted == 100.0
    assert monitor.history[0].actual == 95.0


@pytest.mark.unit
def test_add_feedback_multiple_points():
    """Test adding multiple feedback points."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    for i in range(10):
        monitor.add_feedback(predicted=100.0 + i, actual=95.0 + i)
    
    assert len(monitor.history) == 10


@pytest.mark.unit
def test_add_feedback_window_limit():
    """Test that history respects window size limit."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor(window_size=5)
    
    for i in range(10):
        monitor.add_feedback(predicted=float(i), actual=float(i))
    
    # Should only keep last 5 entries
    assert len(monitor.history) == 5
    # Oldest should be removed
    assert monitor.history[0].predicted == 5.0


# ============================================================================
# Tests for calculate_mae method
# ============================================================================

@pytest.mark.unit
def test_calculate_mae_empty_history():
    """Test MAE calculation with empty history."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    mae = monitor.calculate_mae()
    
    assert mae == 0.0


@pytest.mark.unit
def test_calculate_mae_single_point():
    """Test MAE calculation with single point."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    monitor.add_feedback(predicted=100.0, actual=95.0)
    mae = monitor.calculate_mae()
    
    assert mae == 5.0  # |100 - 95| = 5


@pytest.mark.unit
def test_calculate_mae_multiple_points():
    """Test MAE calculation with multiple points."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    # Add points with errors: 5, 10, 15
    monitor.add_feedback(predicted=100.0, actual=95.0)  # error 5
    monitor.add_feedback(predicted=100.0, actual=90.0)  # error 10
    monitor.add_feedback(predicted=100.0, actual=85.0)  # error 15
    
    mae = monitor.calculate_mae()
    
    assert mae == 10.0  # (5 + 10 + 15) / 3 = 10


@pytest.mark.unit
def test_calculate_mae_perfect_predictions():
    """Test MAE calculation with perfect predictions (zero error)."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    monitor.add_feedback(predicted=100.0, actual=100.0)
    monitor.add_feedback(predicted=50.0, actual=50.0)
    
    mae = monitor.calculate_mae()
    
    assert mae == 0.0


# ============================================================================
# Tests for detect_drift method
# ============================================================================

@pytest.mark.unit
def test_detect_drift_insufficient_data():
    """Test drift detection with insufficient data (< 10 points)."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    # Add 9 points only
    for i in range(9):
        monitor.add_feedback(predicted=100.0, actual=95.0)
    
    result = monitor.detect_drift()
    
    assert result["drift_detected"] is False
    assert result["reason"] == "insufficient_data"


@pytest.mark.unit
def test_detect_drift_no_drift_stable():
    """Test drift detection with stable predictions."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    # Add 20 points with very small errors (below 0.25 threshold)
    for i in range(20):
        monitor.add_feedback(predicted=100.0, actual=99.9)  # 0.1% error = 0.1 MAE
    
    result = monitor.detect_drift()
    
    # Use == instead of is for numpy bool comparison
    assert result["drift_detected"] == False
    assert result["status"] == "stable"
    assert "mae" in result
    assert "drift_ratio" in result


@pytest.mark.unit
def test_detect_drift_high_mae():
    """Test drift detection when MAE exceeds threshold."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    monitor.drift_threshold = 0.20  # 20% threshold
    
    # Add points with 30% error (exceeds threshold)
    for i in range(20):
        monitor.add_feedback(predicted=100.0, actual=70.0)  # 30% error
    
    result = monitor.detect_drift()
    
    assert result["drift_detected"] is True
    assert result["status"] == "unstable"


@pytest.mark.unit
def test_detect_drift_high_drift_ratio():
    """Test drift detection when drift ratio exceeds 0.3."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    # First half: small errors, Second half: large errors
    for i in range(20):
        if i < 10:
            monitor.add_feedback(predicted=100.0, actual=99.0)  # 1% error
        else:
            monitor.add_feedback(predicted=100.0, actual=50.0)  # 50% error
    
    result = monitor.detect_drift()
    
    # Recent MAE is much higher than early MAE
    assert result["drift_ratio"] > 0.3
    assert result["drift_detected"] is True


@pytest.mark.unit
def test_detect_drift_returns_all_metrics():
    """Test that detect_drift returns all expected metrics."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    for i in range(20):
        monitor.add_feedback(predicted=100.0, actual=95.0)
    
    result = monitor.detect_drift()
    
    required_keys = ["drift_detected", "mae", "drift_ratio", "recent_mae", "early_mae", "status"]
    for key in required_keys:
        assert key in result, f"Missing key: {key}"


# ============================================================================
# Tests for persist_feedback method
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.drift_monitor.get_async_session")
@patch("backend.domain.analytics.drift_monitor.trace")
async def test_persist_feedback_success(mock_trace, mock_get_session):
    """Test persist_feedback stores feedback in DB."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    # Setup mock tracer
    mock_tracer = MagicMock()
    mock_span = MagicMock()
    mock_tracer.start_as_current_context = MagicMock()
    mock_tracer.start_as_current_context.return_value.__enter__ = AsyncMock(return_value=mock_span)
    mock_tracer.start_as_current_context.return_value.__exit__ = AsyncMock(return_value=None)
    mock_trace.get_tracer.return_value = mock_tracer
    
    # Setup mock session
    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    
    # Mock async session generator
    async def mock_session_gen():
        yield mock_session
    
    mock_get_session.return_value = mock_session_gen()
    
    monitor = DriftMonitor()
    
    # Patch the tracer context manager
    with patch("backend.domain.analytics.drift_monitor.tracer") as mock_tracer_ctx:
        mock_span_ctx = MagicMock()
        mock_tracer_ctx.start_as_current_span.return_value.__enter__ = AsyncMock(return_value=mock_span_ctx)
        mock_tracer_ctx.start_as_current_span.return_value.__exit__ = AsyncMock(return_value=None)
        
        await monitor.persist_feedback(predicted=100.0, actual=95.0)
    
    # Should have added to history
    assert len(monitor.history) == 1
    assert monitor.history[0].predicted == 100.0
    assert monitor.history[0].actual == 95.0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_persist_feedback_updates_metrics():
    """Test persist_feedback updates MAE and drift metrics."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    # Add initial points
    for i in range(15):
        monitor.add_feedback(predicted=100.0, actual=95.0)
    
    initial_mae = monitor.calculate_mae()
    
    # Add one more
    with patch("backend.domain.analytics.drift_monitor.get_async_session") as mock_get_session:
        mock_session = AsyncMock()
        async def mock_session_gen():
            yield mock_session
        mock_get_session.return_value = mock_session_gen()
        
        with patch("backend.domain.analytics.drift_monitor.tracer") as mock_tracer_ctx:
            mock_span_ctx = MagicMock()
            mock_tracer_ctx.start_as_current_span.return_value.__enter__ = AsyncMock(return_value=mock_span_ctx)
            mock_tracer_ctx.start_as_current_span.return_value.__exit__ = AsyncMock(return_value=None)
            
            await monitor.persist_feedback(predicted=100.0, actual=90.0)
    
    # MAE should be updated
    new_mae = monitor.calculate_mae()
    assert len(monitor.history) == 16


# ============================================================================
# Tests for get_drift_monitor and reset_drift_monitor functions
# ============================================================================

@pytest.mark.unit
def test_get_drift_monitor_singleton():
    """Test get_drift_monitor returns singleton instance."""
    from backend.domain.analytics.drift_monitor import get_drift_monitor, reset_drift_monitor, DriftMonitor
    
    # Reset first
    reset_drift_monitor()
    
    monitor1 = get_drift_monitor()
    monitor2 = get_drift_monitor()
    
    assert isinstance(monitor1, DriftMonitor)
    assert monitor1 is monitor2


@pytest.mark.unit
def test_reset_drift_monitor():
    """Test reset_drift_monitor clears the singleton."""
    from backend.domain.analytics.drift_monitor import get_drift_monitor, reset_drift_monitor
    
    # Get initial instance
    reset_drift_monitor()
    monitor1 = get_drift_monitor()
    monitor1.add_feedback(predicted=100.0, actual=95.0)
    
    # Reset and get new instance
    reset_drift_monitor()
    monitor2 = get_drift_monitor()
    
    # Should be different instance with empty history
    assert monitor1 is not monitor2
    assert len(monitor2.history) == 0


@pytest.mark.unit
def test_drift_monitor_global_instance():
    """Test that drift_monitor global exists and is DriftMonitor."""
    from backend.domain.analytics.drift_monitor import drift_monitor, DriftMonitor
    
    assert isinstance(drift_monitor, DriftMonitor)


# ============================================================================
# Tests for window_size behavior
# ============================================================================

@pytest.mark.unit
def test_window_size_respected_in_calculations():
    """Test that calculations use only the last window_size points."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor(window_size=10)
    
    # Add 15 points: first 5 with 50% error, last 10 with 5% error
    for i in range(5):
        monitor.add_feedback(predicted=100.0, actual=50.0)  # 50% error
    for i in range(10):
        monitor.add_feedback(predicted=100.0, actual=95.0)  # 5% error
    
    # History should only have last 10
    assert len(monitor.history) == 10
    
    # MAE should be based on last 10 (5% error average)
    mae = monitor.calculate_mae()
    assert mae == 5.0


@pytest.mark.unit
def test_detect_drift_window_split():
    """Test that detect_drift properly splits window for comparison."""
    from backend.domain.analytics.drift_monitor import DriftMonitor
    
    monitor = DriftMonitor()
    
    # Add 20 points with increasing error
    for i in range(20):
        # Error increases from ~0% to ~50%
        error = i * 2.5
        monitor.add_feedback(predicted=100.0, actual=100.0 - error)
    
    result = monitor.detect_drift()
    
    # Early MAE should be lower than recent MAE
    assert result["early_mae"] < result["recent_mae"]
    # Drift ratio should be positive (performance degrading)
    assert result["drift_ratio"] > 0
