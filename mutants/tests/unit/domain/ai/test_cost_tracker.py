"""Tests for LLM Cost Tracker - Industrial-grade coverage.

Based on actual implementation in apps/backend/domain/ai/cost_tracker.py.
Pricing verified for 2026 rates.
"""

import pytest
from datetime import datetime
from backend.domain.ai.cost_tracker import LLMCostTracker, LLMUsage

@pytest.fixture
def tracker():
    return LLMCostTracker()

@pytest.mark.unit
class TestLLMCostTracker:
    """Tests for LLMCostTracker implementation."""

    def test_calculate_cost_gemini_15_flash(self, tracker):
        """Test cost calculation for Gemini 1.5 Flash (below threshold)."""
        # 1.5 Flash: input=0.075, output=0.30 per 1M
        # Use 100k total tokens to stay below 200k threshold
        cost = tracker.calculate_cost("gemini-1.5-flash", 50_000, 50_000)
        expected = (50_000 * 0.075 / 1_000_000) + (50_000 * 0.30 / 1_000_000)
        assert cost == pytest.approx(expected, rel=1e-6)

    def test_calculate_cost_gemini_25_flash(self, tracker):
        """Test cost calculation for Gemini 2.5 Flash (below threshold)."""
        # 2.5 Flash: input=0.30, output=2.50 per 1M
        cost = tracker.calculate_cost("gemini-2.5-flash", 50_000, 50_000)
        expected = (50_000 * 0.30 / 1_000_000) + (50_000 * 2.50 / 1_000_000)
        assert cost == pytest.approx(expected, rel=1e-6)

    def test_calculate_cost_gpt4o(self, tracker):
        """Test cost calculation for GPT-4o (below threshold)."""
        # gpt-4o: input=2.50, output=10.00 per 1M
        cost = tracker.calculate_cost("gpt-4o", 50_000, 50_000)
        expected = (50_000 * 2.50 / 1_000_000) + (50_000 * 10.00 / 1_000_000)
        assert cost == pytest.approx(expected, rel=1e-6)

    def test_context_surcharge(self, tracker):
        """Test that 2x surcharge is applied above 200k tokens."""
        # Exactly 200k (boundary - no surcharge)
        cost_200k = tracker.calculate_cost("gemini-2.5-flash", 100_000, 100_000)
        base_expected = (100_000 * 0.3 / 1_000_000) + (100_000 * 2.5 / 1_000_000) # 0.03 + 0.25 = 0.28
        assert cost_200k == pytest.approx(base_expected, rel=1e-6)
        
        # 200,001 tokens (above threshold - surcharge applies)
        cost_200k_plus = tracker.calculate_cost("gemini-2.5-flash", 100_001, 100_000)
        base_up = (100_001 * 0.3 / 1_000_000) + (100_000 * 2.5 / 1_000_000)
        assert cost_200k_plus == pytest.approx(base_up * 2, rel=1e-6)

    def test_unknown_model_fallback(self, tracker):
        """Test fallback to gemini-2.5-flash for unknown models."""
        cost_unknown = tracker.calculate_cost("mystical-model-7", 10_000, 0)
        cost_flash = tracker.calculate_cost("gemini-2.5-flash", 10_000, 0)
        assert cost_unknown == cost_flash

    def test_record_usage(self, tracker):
        """Test recording usage and history growth."""
        cost = tracker.record_usage("gemini-2.5-flash", 1000, 1000, user_id="u1")
        assert cost > 0
        assert len(tracker.usage_history) == 1
        assert tracker.usage_history[0].user_id == "u1"

    def test_history_limit(self, tracker):
        """Test history max limit (10000)."""
        tracker.max_history_entries = 5
        for i in range(10):
            tracker.record_usage("gemini-1.5-flash", 1, 1)
        assert len(tracker.usage_history) == 5

    def test_cost_summary(self, tracker):
        """Test cost summary aggregation."""
        tracker.record_usage("gemini-1.5-flash", 1000, 1000, user_id="u1")
        tracker.record_usage("gemini-2.5-flash", 2000, 2000, user_id="u1")
        
        summary = tracker.get_cost_summary()
        assert summary["total_calls"] == 2
        assert len(summary["by_model"]) == 2
        assert summary["top_users_by_cost"][0]["user_id"] == "u1"

    def test_cache_metrics(self, tracker):
        """Test cache hit/miss tracking."""
        tracker.record_cache_hit()
        tracker.record_cache_hit()
        tracker.record_cache_miss()
        
        rate = tracker._get_cache_hit_rate()
        assert rate == pytest.approx(0.6667, abs=1e-4)

    def test_roi_and_ceai(self, tracker):
        """Test 2026 KPI calculations."""
        # Use 50k tokens to avoid surcharge
        cost = tracker.record_usage("gemini-2.5-flash", 50_000, 50_000) # $0.14
        
        ceai = tracker.calculate_ceai()
        assert ceai == pytest.approx(cost, rel=1e-6)
        
        roi = tracker.calculate_roi_per_token(total_revenue=1.0)
        # Revenue 1.0, Cost 0.14, Profit 0.86
        # Tokens 100k. ROI per 1k = 0.86 / 100 = 0.0086
        assert roi["profit"] == pytest.approx(0.86, rel=1e-6)
        assert roi["roi_per_1k_tokens"] == pytest.approx(0.0086, rel=1e-6)
