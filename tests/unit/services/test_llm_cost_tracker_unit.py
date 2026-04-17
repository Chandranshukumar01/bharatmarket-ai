"""Elite tests for llm_cost_tracker - Industrial-grade coverage."""

import pytest

from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timedelta


@pytest.mark.unit
class TestLLMCostTracker:
    """Elite tests for LLM Cost Tracker."""
    
    @pytest.mark.unit
    def test_cost_tracker_initialization(self):
        """Test cost tracker initialization."""
        from backend.domain.ai.cost_tracker import LLMCostTracker, LLMUsage, cost_tracker
        
        tracker = LLMCostTracker()
        
        assert tracker is not None
    
    @pytest.mark.unit
    def test_record_usage(self):
        """Test tracking LLM API call costs via record_usage."""
        from backend.domain.ai.cost_tracker import LLMCostTracker, LLMUsage, cost_tracker
        
        tracker = LLMCostTracker()
        
        # Record an API call
        cost = tracker.record_usage(
            model="gpt-4o",
            input_tokens=1500,
            output_tokens=800,
            user_id="user_123",
            campaign_id="camp_456"
        )
        
        # Cost should be calculated and returned
        assert cost > 0
        assert isinstance(cost, float)
        
        # Verify usage was recorded
        assert len(tracker.usage_history) == 1
        usage = tracker.usage_history[0]
        assert usage.model == "gpt-4o"
        assert usage.input_tokens == 1500
        assert usage.output_tokens == 800
        assert usage.user_id == "user_123"
        assert usage.campaign_id == "camp_456"
        assert usage.cost_usd == cost
    
    @pytest.mark.unit
    def test_calculate_model_cost(self):
        """Test calculating cost for specific model."""
        from backend.domain.ai.cost_tracker import LLMCostTracker
        
        tracker = LLMCostTracker()
        
        model = "gemini-1.5-flash"
        input_tokens = 1000000
        output_tokens = 1000000
        
        # 1M tokens each: input=0.075, output=0.30 -> 0.375 base
        # 2M total tokens > 200k threshold -> 2x surcharge = 0.75
        cost = tracker.calculate_cost(model, input_tokens, output_tokens)
        
        assert cost == 0.75
    
    @pytest.mark.unit
    def test_get_cost_summary_basic(self):
        """Test getting cost summary for period."""
        from backend.domain.ai.cost_tracker import LLMCostTracker
        
        tracker = LLMCostTracker()
        tracker.record_usage("gemini-1.5-flash", 1000, 1000)
        
        summary = tracker.get_cost_summary(days=7)
        
        assert "total_cost_usd" in summary
        assert "total_calls" in summary
        assert summary["total_calls"] == 1
    
    @pytest.mark.unit
    def test_cost_per_effective_interaction(self):
        """Test KPI: Cost per Effective AI Interaction (2026 KPI)."""
        from backend.domain.ai.cost_tracker import LLMCostTracker
        
        tracker = LLMCostTracker()
        tracker.record_usage("gemini-1.5-flash", 1000, 1000)
        
        ceai = tracker.calculate_ceai()
        assert ceai > 0
    
    @pytest.mark.unit
    def test_roi_per_token(self):
        """Test ROI per 1k tokens metric."""
        from backend.domain.ai.cost_tracker import LLMCostTracker
        
        tracker = LLMCostTracker()
        tracker.record_usage("gemini-1.5-flash", 1000, 1000)
        
        roi = tracker.calculate_roi_per_token(total_revenue=100.0)
        assert "roi_per_1k_tokens" in roi
        assert roi["revenue"] == 100.0
