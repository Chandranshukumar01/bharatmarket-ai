"""Unit tests for LLM Cost Tracker."""

import pytest
from datetime import datetime, timedelta
from apps.backend.services.llm_cost_tracker import LLMCostTracker, LLMUsage, cost_tracker

def test_calculate_cost():
    """Test cost calculation logic for various models."""
    tracker = LLMCostTracker()
    
    # Test gemini-1.5-flash (below context threshold to avoid surcharge)
    # Input: $0.075 / 1M tokens, Output: $0.30 / 1M tokens
    # 100,000 input tokens = $0.0075
    # 100,000 output tokens = $0.03
    cost = tracker.calculate_cost("gemini-1.5-flash", 100_000, 100_000)
    assert cost == 0.0375
    
    # Test gpt-4o (below context threshold)
    # Input: $2.50 / 1M tokens, Output: $10.00 / 1M tokens
    cost = tracker.calculate_cost("gpt-4o", 100_000, 100_000)
    # (100k/1M)*2.50 = 0.25
    # (100k/1M)*10.00 = 1.00
    # Total = 1.25
    assert cost == 1.25
    
    # Test default model (gemini-2.5-flash when unknown)
    cost = tracker.calculate_cost("unknown-model", 100_000, 100_000)
    # gemini-2.5-flash: input=0.30, output=2.50 per 1M
    # (100k/1M)*0.30 = 0.03
    # (100k/1M)*2.50 = 0.25
    # Total = 0.28
    assert cost == 0.28

def test_record_usage():
    """Test recording usage history."""
    tracker = LLMCostTracker()
    
    cost1 = tracker.record_usage("gemini-1.5-flash", 1000, 500, user_id="user_1", campaign_id="camp_1")
    cost2 = tracker.record_usage("gpt-4o", 2000, 1000, user_id="user_1")
    
    assert len(tracker.usage_history) == 2
    assert tracker.usage_history[0].model == "gemini-1.5-flash"
    assert tracker.usage_history[0].cost_usd == cost1
    assert tracker.usage_history[1].user_id == "user_1"
    assert tracker.usage_history[1].cost_usd == cost2

def test_get_cost_summary_aggregation():
    """Test the summary aggregation logic."""
    tracker = LLMCostTracker()
    
    # Inject some usage history (below context threshold to avoid surcharge)
    # 1. Recent usage
    tracker.record_usage("gemini-1.5-flash", 100_000, 0, user_id="user_a") # $0.0075
    tracker.record_usage("gemini-1.5-flash", 100_000, 0, user_id="user_b") # $0.0075
    tracker.record_usage("gpt-4o", 0, 100_000, user_id="user_a")           # $1.00
    
    # 2. Old usage (should be excluded)
    old_usage = LLMUsage(
        model="gemini-1.5-flash",
        input_tokens=100_000,
        output_tokens=0,
        cost_usd=0.0075,
        timestamp=datetime.utcnow() - timedelta(days=40),
        user_id="user_a"
    )
    tracker.usage_history.append(old_usage)
    
    summary = tracker.get_cost_summary(days=30)
    
    assert summary["total_calls"] == 3
    assert summary["total_cost_usd"] == 1.015 # 0.0075 + 0.0075 + 1.00
    assert summary["by_model"]["gemini-1.5-flash"] == 0.015
    assert summary["by_model"]["gpt-4o"] == 1.0
    
    # Top users
    # user_a: 0.0075 + 1.00 = 1.0075
    # user_b: 0.0075
    top_users = summary["top_users_by_cost"]
    assert top_users[0]["user_id"] == "user_a"
    assert top_users[0]["cost"] == 1.0075
    assert top_users[1]["user_id"] == "user_b"
    assert top_users[1]["cost"] == 0.0075

def test_cache_stats():
    """Test cache hit rate calculation."""
    tracker = LLMCostTracker()
    
    assert tracker._get_cache_hit_rate() == 0.0
    
    tracker.record_cache_hit()
    tracker.record_cache_hit()
    tracker.record_cache_miss()
    
    # 2 hits, 1 miss -> 2/3 = 0.6667
    assert tracker._get_cache_hit_rate() == 0.6667
    
    summary = tracker.get_cost_summary()
    assert summary["cache_hit_rate"] == 0.6667

def test_singleton_instance():
    """Verify the global singleton instance."""
    assert isinstance(cost_tracker, LLMCostTracker)
    # Ensure it's the same instance exported
    from backend.services.llm_cost_tracker import cost_tracker as ct2
    assert cost_tracker is ct2
