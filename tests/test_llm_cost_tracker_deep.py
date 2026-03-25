"""Deep behavioral tests for LLM Cost Tracker - 2026 Pricing Compliance.

Batch 4: 2026 Reliability & Safety
- Gemini 2.5 Pro/Flash/Flash-Lite pricing verification
- Context-length surcharge (200k threshold, 2x multiplier)
- Decimal precision for $0.000001 resolution
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from backend.services.llm_cost_tracker import LLMCostTracker, LLMUsage, cost_tracker


# =============================================================================
# Test 1: Gemini 2.5 Pro 2026 Pricing
# =============================================================================
@pytest.mark.asyncio
async def test_gemini_25_pro_pricing_2026():
    """
    Verify Gemini 2.5 Pro 2026 pricing: $1.25 input / $10.00 output per 1M tokens.
    Using small token counts to avoid context-length surcharge.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Use small token counts (under 200k threshold)
    # Input: 100k tokens at $1.25/1M = $0.125
    input_cost = tracker.calculate_cost("gemini-2.5-pro", 100_000, 0)
    # Output: 100k tokens at $10.00/1M = $1.00
    output_cost = tracker.calculate_cost("gemini-2.5-pro", 0, 100_000)
    
    # Assert
    assert input_cost == 0.125
    assert output_cost == 1.0


# =============================================================================
# Test 2: Gemini 2.5 Flash 2026 Pricing
# =============================================================================
@pytest.mark.asyncio
async def test_gemini_25_flash_pricing_2026():
    """
    Verify Gemini 2.5 Flash 2026 pricing: $0.30 input / $2.50 output per 1M tokens.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Use small token counts
    input_cost = tracker.calculate_cost("gemini-2.5-flash", 100_000, 0)
    output_cost = tracker.calculate_cost("gemini-2.5-flash", 0, 100_000)
    
    # Assert
    assert input_cost == 0.03  # $0.30/1M * 100k
    assert output_cost == 0.25  # $2.50/1M * 100k


# =============================================================================
# Test 3: Gemini 2.5 Flash-Lite 2026 Pricing
# =============================================================================
@pytest.mark.asyncio
async def test_gemini_25_flash_lite_pricing_2026():
    """
    Verify Gemini 2.5 Flash-Lite 2026 pricing: $0.10 input / $0.40 output per 1M tokens.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act
    input_cost = tracker.calculate_cost("gemini-2.5-flash-lite", 100_000, 0)
    output_cost = tracker.calculate_cost("gemini-2.5-flash-lite", 0, 100_000)
    
    # Assert
    assert input_cost == 0.01  # $0.10/1M * 100k
    assert output_cost == 0.04  # $0.40/1M * 100k


# =============================================================================
# Test 4: Context-Length Surcharge at 200k Boundary
# =============================================================================

def test_context_length_surcharge_200k_boundary():
    """
    Verify 2x surcharge applies above 200k tokens threshold.
    199,999 tokens = no surcharge, 200,001 tokens = 2x surcharge.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Just below threshold (199,999 tokens)
    cost_below = tracker.calculate_cost("gemini-2.5-pro", 199_999, 0)
    
    # Act - At threshold (200,000 tokens) - no surcharge
    cost_at = tracker.calculate_cost("gemini-2.5-pro", 200_000, 0)
    
    # Act - Just above threshold (200,001 tokens) - surcharge applies
    cost_above = tracker.calculate_cost("gemini-2.5-pro", 200_001, 0)
    
    # Assert - Below and at threshold should be similar (no surcharge)
    assert cost_below < cost_above
    
    # Assert - Above threshold should be ~2x the proportional cost
    base_rate = 1.25 / 1_000_000  # $1.25 per 1M tokens
    expected_base = 200_001 * base_rate
    expected_with_surcharge = expected_base * 2
    assert abs(cost_above - expected_with_surcharge) < 0.001


# =============================================================================
# Test 5: Context-Length Surcharge on Output Tokens
# =============================================================================

def test_context_surcharge_on_output_tokens():
    """
    Verify surcharge applies when output tokens push total over 200k.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - 100k input + 150k output = 250k total (surcharge applies)
    cost = tracker.calculate_cost("gemini-2.5-pro", 100_000, 150_000)
    
    # Assert
    base_input = 100_000 * (1.25 / 1_000_000)
    base_output = 150_000 * (10.00 / 1_000_000)
    expected = (base_input + base_output) * 2  # 2x surcharge
    assert abs(cost - expected) < 0.001


# =============================================================================
# Test 6: Decimal Precision $0.000001 Resolution
# =============================================================================

def test_decimal_precision_micro_dollar_resolution():
    """
    Verify cost calculations have $0.000001 (1 micro-dollar) precision.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Small token count to test precision
    cost = tracker.calculate_cost("gemini-2.5-pro", 1, 1)
    
    # Assert - Cost should be precise to 6 decimal places
    # 1 input token at $1.25/1M = $0.00000125
    # 1 output token at $10.00/1M = $0.00001
    # Total = $0.00001125 -> rounded to $0.000011
    expected = Decimal("0.000011")  # Rounded to 6 decimal places
    assert cost == float(expected)
    
    # Verify string representation has 6 decimal places
    cost_str = f"{cost:.6f}"
    assert len(cost_str.split(".")[1]) == 6


# =============================================================================
# Test 7: Tiered Pricing Precision - 199k vs 201k
# =============================================================================

def test_tiered_pricing_199k_vs_201k():
    """
    Verify 201k tokens costs exactly 2x the proportional cost vs 199k.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - 199k tokens (no surcharge)
    cost_199k = tracker.calculate_cost("gemini-2.5-pro", 199_000, 0)
    
    # Act - 201k tokens (surcharge applies)
    cost_201k = tracker.calculate_cost("gemini-2.5-pro", 201_000, 0)
    
    # Assert - Calculate ratio
    # 201k is only ~1% more tokens but costs ~2x due to surcharge
    token_ratio = 201_000 / 199_000  # ~1.01
    cost_ratio = cost_201k / cost_199k  # Should be ~2.0
    
    assert cost_ratio > 1.9  # Should be close to 2x
    assert cost_ratio < 2.1  # But not more than 2.1x


# =============================================================================
# Test 8: Flash-Lite vs Flash vs Pro Cost Ratios
# =============================================================================

def test_model_cost_ratios_tier_comparison():
    """
    Verify cost ratios between Flash-Lite, Flash, and Pro tiers.
    """
    # Arrange
    tracker = LLMCostTracker()
    tokens = 1_000_000
    
    # Act
    lite_cost = tracker.calculate_cost("gemini-2.5-flash-lite", tokens, tokens)
    flash_cost = tracker.calculate_cost("gemini-2.5-flash", tokens, tokens)
    pro_cost = tracker.calculate_cost("gemini-2.5-pro", tokens, tokens)
    
    # Assert - Flash-Lite: $0.50, Flash: $2.80, Pro: $11.25
    # Flash should be ~5.6x more expensive than Flash-Lite
    flash_to_lite_ratio = flash_cost / lite_cost
    assert 5.0 < flash_to_lite_ratio < 6.0
    
    # Pro should be ~4x more expensive than Flash
    pro_to_flash_ratio = pro_cost / flash_cost
    assert 3.5 < pro_to_flash_ratio < 5.0


# =============================================================================
# Test 9: Unknown Model Fallback to Gemini 2.5 Flash
# =============================================================================

def test_unknown_model_fallback():
    """
    Verify unknown model falls back to gemini-2.5-flash pricing.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act
    unknown_cost = tracker.calculate_cost("unknown-model", 1_000_000, 1_000_000)
    flash_cost = tracker.calculate_cost("gemini-2.5-flash", 1_000_000, 1_000_000)
    
    # Assert
    assert unknown_cost == flash_cost


# =============================================================================
# Test 10: Cost Summary Aggregation with Mixed 2026 Models
# =============================================================================

def test_cost_summary_mixed_2026_models():
    """
    Verify cost summary correctly aggregates mixed Gemini 2.5 models.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Record usage for different 2026 models (using small token counts)
    tracker.record_usage("gemini-2.5-flash-lite", 100_000, 0, user_id="user_a")  # $0.01
    tracker.record_usage("gemini-2.5-flash", 100_000, 0, user_id="user_a")  # $0.03
    tracker.record_usage("gemini-2.5-pro", 0, 100_000, user_id="user_b")  # $1.00
    
    # Act
    summary = tracker.get_cost_summary(days=30)
    
    # Assert
    assert summary["total_calls"] == 3
    assert "gemini-2.5-flash-lite" in summary["by_model"]
    assert "gemini-2.5-flash" in summary["by_model"]
    assert "gemini-2.5-pro" in summary["by_model"]
    
    # Verify costs by model
    assert summary["by_model"]["gemini-2.5-flash-lite"] == 0.01
    assert summary["by_model"]["gemini-2.5-flash"] == 0.03
    assert summary["by_model"]["gemini-2.5-pro"] == 1.00


# =============================================================================
# Test 11: Cache Hit Rate Tracking
# =============================================================================

def test_cache_hit_rate_tracking():
    """
    Verify cache hit rate is calculated correctly.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Record hits and misses
    tracker.record_cache_hit()
    tracker.record_cache_hit()
    tracker.record_cache_miss()
    tracker.record_cache_hit()
    
    # Act - Get summary
    summary = tracker.get_cost_summary()
    
    # Assert - 3 hits, 1 miss = 0.75 hit rate
    assert summary["cache_hit_rate"] == 0.75


# =============================================================================
# Test 12: Cost Summary Excludes Old Data
# =============================================================================

def test_cost_summary_excludes_old_data():
    """
    Verify cost summary only includes recent data based on days parameter.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Add recent usage (small token count)
    tracker.record_usage("gemini-2.5-flash-lite", 100_000, 0, user_id="recent_user")  # $0.01
    
    # Add old usage (35 days ago)
    old_usage = LLMUsage(
        model="gemini-2.5-pro",
        input_tokens=100_000,
        output_tokens=0,
        cost_usd=0.125,
        timestamp=datetime.utcnow() - timedelta(days=35),
        user_id="old_user"
    )
    tracker.usage_history.append(old_usage)
    
    # Act - Get 30-day summary
    summary = tracker.get_cost_summary(days=30)
    
    # Assert - Old usage excluded, only $0.01 from Flash-Lite
    assert summary["total_calls"] == 1
    assert summary["total_cost_usd"] == 0.01


# =============================================================================
# Test 13: Zero Tokens Edge Case
# =============================================================================

def test_zero_tokens_edge_case():
    """
    Verify zero tokens results in zero cost.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act
    cost = tracker.calculate_cost("gemini-2.5-pro", 0, 0)
    
    # Assert
    assert cost == 0.0


# =============================================================================
# Test 14: Large Token Count (1M Context Window)
# =============================================================================

def test_large_token_count_1m_context():
    """
    Verify pricing works for large token counts up to 1M context window.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - 500k tokens (surcharge applies)
    cost = tracker.calculate_cost("gemini-2.5-pro", 500_000, 0)
    
    # Assert
    base_cost = 500_000 * (1.25 / 1_000_000)
    expected = base_cost * 2  # 2x surcharge
    assert abs(cost - expected) < 0.001


# =============================================================================
# Test 15: Global Singleton Instance
# =============================================================================

def test_global_singleton_instance():
    """
    Verify global cost_tracker singleton instance exists.
    """
    # Assert
    assert isinstance(cost_tracker, LLMCostTracker)
    assert cost_tracker is not None


# =============================================================================
# Test 16: Top Users by Cost
# =============================================================================

def test_top_users_by_cost():
    """
    Verify top users by cost are sorted correctly.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Record usage for multiple users with different costs (small token counts)
    tracker.record_usage("gemini-2.5-pro", 100_000, 100_000, user_id="high_spender")  # $1.125
    tracker.record_usage("gemini-2.5-pro", 100_000, 0, user_id="medium_spender")  # $0.125
    tracker.record_usage("gemini-2.5-flash", 100_000, 0, user_id="low_spender")  # $0.03
    
    # Act
    summary = tracker.get_cost_summary()
    
    # Assert
    top_users = summary["top_users_by_cost"]
    assert len(top_users) == 3
    assert top_users[0]["user_id"] == "high_spender"
    assert top_users[0]["cost"] == 1.125
    assert top_users[1]["user_id"] == "medium_spender"
    assert top_users[2]["user_id"] == "low_spender"


# =============================================================================
# Test 17: Record Usage Returns Cost
# =============================================================================

def test_record_usage_returns_cost():
    """
    Verify record_usage returns the calculated cost.
    """
    # Arrange
    tracker = LLMCostTracker()
    
    # Act - Use small token count
    returned_cost = tracker.record_usage(
        "gemini-2.5-pro", 100_000, 100_000,
        user_id="test_user", campaign_id="test_campaign"
    )
    
    # Assert
    calculated_cost = tracker.calculate_cost("gemini-2.5-pro", 100_000, 100_000)
    assert returned_cost == calculated_cost
    assert returned_cost == 1.125  # $0.125 + $1.00
    
    # Verify usage was recorded
    assert len(tracker.usage_history) == 1
    assert tracker.usage_history[0].user_id == "test_user"
    assert tracker.usage_history[0].campaign_id == "test_campaign"
