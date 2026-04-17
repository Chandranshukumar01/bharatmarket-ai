"""Tests for SLO Tracker - Industrial-grade coverage.

Based on actual implementation in apps/backend/quality_control/validation/slo_tracker.py.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock
from backend.quality_control.validation.slo_tracker import SLOTracker, SLOResult

@pytest.fixture
def tracker():
    return SLOTracker()

@pytest.mark.unit
class TestSLOTracker:
    """Tests for SLOTracker implementation."""

    def test_initialization_slo_tracker(self, tracker):
        """Test SLOTracker initialization."""
        assert "latency_p95" in tracker.slos
        assert "error_rate" in tracker.slos
        assert len(tracker.latency_window) == 0

    def test_record_metrics(self, tracker):
        """Test recording various metrics."""
        tracker.record_latency(100.5)
        tracker.record_error(False)
        tracker.record_availability(True)
        tracker.record_prediction_accuracy(0.12)
        tracker.record_cache_hit(True)
        
        assert len(tracker.latency_window) == 1
        assert len(tracker.error_window) == 1
        assert len(tracker.availability_window) == 1
        assert len(tracker.prediction_accuracy_window) == 1
        assert len(tracker.cache_hit_window) == 1

    def test_check_latency_slo(self, tracker):
        """Test latency SLO checking."""
        # Need 100 samples to trigger check
        for _ in range(100):
            tracker.record_latency(100.0)
        
        results = tracker.check_all_slos()
        latency_result = next(r for r in results if r.slo_name == "latency_p95")
        
        assert latency_result.actual == 100.0
        assert latency_result.compliant is True

    def test_check_error_rate_slo(self, tracker):
        """Test error rate SLO checking."""
        for _ in range(1200):
            tracker.record_error(False)
        tracker.record_error(True) # 1 error out of 1201 requests < 0.001
        
        results = tracker.check_all_slos()
        error_result = next(r for r in results if r.slo_name == "error_rate")
        
        assert error_result.actual <= 0.001
        assert error_result.compliant is True

    def test_violation_handler(self, tracker):
        """Test that violation handlers are triggered."""
        handler = MagicMock()
        tracker.register_violation_handler(handler)
        
        # Trigger a violation (latency > 500ms)
        for _ in range(100):
            tracker.record_latency(600.0)
            
        tracker.check_all_slos()
        
        handler.assert_called()
        args, _ = handler.call_args
        result = args[0]
        assert isinstance(result, SLOResult)
        assert result.slo_name == "latency_p95"
        assert result.compliant is False

    def test_error_budget_status(self, tracker):
        """Test error budget reporting."""
        # Record some errors to consume budget
        for _ in range(100):
            tracker.record_error(True)
        
        tracker.check_all_slos()
        status = tracker.get_error_budget_status()
        
        assert "error_rate" in status
        assert status["error_rate"]["consumed"] > 0
        assert "percent_consumed" in status["error_rate"]

    def test_get_slo_summary(self, tracker):
        """Test overall summary generation."""
        summary = tracker.get_slo_summary()
        assert "slos" in summary
        assert "error_budgets" in summary
        assert "recent_violations" in summary

    def test_reset_error_budget(self, tracker):
        """Test budget reset functionality."""
        tracker.record_error(True)
        for _ in range(100):
            tracker.record_error(True)
        tracker.check_all_slos()
        
        assert tracker.error_budget_consumed["error_rate"] > 0
        
        tracker.reset_error_budget()
        assert tracker.error_budget_consumed["error_rate"] == 0.0
