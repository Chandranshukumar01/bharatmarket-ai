"""Tests for Event Loop Lag Monitor - Detect blocking operations in production.
"""

import asyncio
import logging
import time
import pytest
from unittest.mock import patch, MagicMock
from backend.utils.event_loop_monitor import EventLoopMonitor, start_global_monitor, get_global_monitor, check_loop_health

@pytest.mark.unit
class TestEventLoopMonitor:
    """Tests for EventLoopMonitor implementation."""
    
    def test_initialization_event_loop_monitor(self):
        """Test monitor initialization with default settings."""
        monitor = EventLoopMonitor()
        assert monitor.warning_threshold_ms == 50.0
        assert monitor.sampling_interval_ms == 100.0
        assert monitor.max_samples == 1000
        assert monitor._monitoring is False
        assert monitor._task is None

    def test_custom_initialization(self):
        """Test monitor initialization with custom settings."""
        monitor = EventLoopMonitor(
            warning_threshold_ms=100.0,
            sampling_interval_ms=200.0,
            max_samples=500
        )
        assert monitor.warning_threshold_ms == 100.0
        assert monitor.sampling_interval_ms == 200.0
        assert monitor.max_samples == 500

    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Test starting and stopping the monitor."""
        monitor = EventLoopMonitor(sampling_interval_ms=10.0)
        await monitor.start()
        assert monitor._monitoring is True
        assert monitor._task is not None
        assert not monitor._task.done()
        
        await monitor.stop()
        assert monitor._monitoring is False
        assert monitor._task is None

    @pytest.mark.asyncio
    async def test_measure_lag(self):
        """Test lag measurement logic."""
        monitor = EventLoopMonitor()
        # Initial state has no samples
        stats = monitor.get_stats()
        assert stats["sample_count"] == 0
        
        # Measure lag manually
        await monitor._measure_lag()
        
        stats = monitor.get_stats()
        assert stats["sample_count"] == 1
        assert "max_lag_ms" in stats
        assert stats["max_lag_ms"] >= 0

    @pytest.mark.asyncio
    async def test_high_lag_warning(self, caplog):
        """Test that high lag triggers a warning log."""
        monitor = EventLoopMonitor(warning_threshold_ms=1.0) # Very low threshold
        
        with caplog.at_level(logging.WARNING):
            # Simulate a block by sleeping
            with patch('time.perf_counter', side_effect=[0, 0.5]): # 0.5s = 500ms lag
                await monitor._measure_lag()
        
        assert "EVENT_LOOP_LAG" in caplog.text

    def test_get_stats_empty(self):
        """Test stats when no samples are present."""
        monitor = EventLoopMonitor()
        stats = monitor.get_stats()
        assert stats["sample_count"] == 0
        assert stats["max_lag_ms"] == 0

    @pytest.mark.asyncio
    async def test_get_recent_high_lags(self):
        """Test retrieving recent high lag samples."""
        monitor = EventLoopMonitor()
        # Inject some samples
        from backend.utils.event_loop_monitor import LagSample
        monitor._samples = [
            LagSample(timestamp=time.time(), lag_ms=10.0),
            LagSample(timestamp=time.time(), lag_ms=60.0),
            LagSample(timestamp=time.time(), lag_ms=20.0),
            LagSample(timestamp=time.time(), lag_ms=70.0),
        ]
        
        high_lags = monitor.get_recent_high_lags(threshold_ms=50.0)
        assert len(high_lags) == 2
        assert high_lags[0].lag_ms == 60.0
        assert high_lags[1].lag_ms == 70.0

@pytest.mark.unit
@pytest.mark.asyncio
async def test_global_monitor():
    """Test global monitor helper functions."""
    await start_global_monitor(warning_threshold_ms=75.0)
    monitor = get_global_monitor()
    assert monitor is not None
    assert monitor.warning_threshold_ms == 75.0
    assert monitor._monitoring is True
    
    await monitor.stop()

@pytest.mark.unit
@pytest.mark.asyncio
async def test_check_loop_health():
    """Test the standalone health check function."""
    healthy, lag = await check_loop_health(threshold_ms=100.0)
    assert isinstance(healthy, bool)
    assert isinstance(lag, (int, float))
    assert lag >= 0
