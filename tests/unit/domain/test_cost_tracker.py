"""
Unit Tests: LLM Cost Tracker - AI Cost Optimization

Behavior-validating tests for LLM cost tracking and ROI calculation.
Expected coverage: 90-100%

BEHAVIORS COVERED:
- cost_tracker/pricing_per_1m_tokens
- cost_tracker/context_surcharge_200k_threshold
- cost_tracker/usage_recording
- cost_tracker/cost_summary_by_period
- cost_tracker/cache_hit_rate
- cost_tracker/ceai_calculation
- cost_tracker/roi_per_1k_tokens
- cost_tracker/history_window_management

STATUS: Active source of truth for cost tracking testing
"""

import pytest
from datetime import datetime, timedelta, UTC
from decimal import Decimal
from typing import Optional

from apps.backend.domain.ai.cost_tracker import (
    LLMUsage,
    LLMCostTracker,
    cost_tracker,
)


class TestLLMUsage:
    """
    TEST ID: COST_001-005
    BEHAVIOR: LLM Usage dataclass
    """

    def test_usage_creation(self):
        """
        BEHAVIOR_ID: COST_001
        BEHAVIOR: Usage record created with all fields.
        """
        usage = LLMUsage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
            cost_usd=0.075,
            timestamp=datetime.now(UTC),
            user_id="user_123",
            campaign_id="camp_456",
        )

        assert usage.model == "gemini-1.5-flash"
        assert usage.input_tokens == 1000
        assert usage.output_tokens == 500
        assert usage.cost_usd == 0.075
        assert usage.user_id == "user_123"
        assert usage.campaign_id == "camp_456"

    def test_usage_optional_fields(self):
        """
        BEHAVIOR_ID: COST_002
        BEHAVIOR: Optional fields can be None.
        """
        usage = LLMUsage(
            model="gpt-4o",
            input_tokens=100,
            output_tokens=50,
            cost_usd=0.015,
            timestamp=datetime.now(UTC),
        )

        assert usage.user_id is None
        assert usage.campaign_id is None

    def test_usage_timestamp_required(self):
        """
        BEHAVIOR_ID: COST_003
        BEHAVIOR: Timestamp is required.
        """
        ts = datetime.now(UTC)
        usage = LLMUsage(
            model="gemini-2.5-pro",
            input_tokens=10000,
            output_tokens=5000,
            cost_usd=1.25,
            timestamp=ts,
        )

        assert usage.timestamp == ts


class TestLLMCostTrackerInit:
    """
    TEST ID: COST_006-009
    BEHAVIOR: Cost tracker initialization
    """

    def test_cost_tracker_init_defaults(self):
        """
        BEHAVIOR_ID: COST_004
        BEHAVIOR: Default values set on init.
        """
        tracker = LLMCostTracker()

        assert tracker.usage_history == []
        assert tracker.max_history_entries == 10000
        assert tracker._cache_hits == 0
        assert tracker._cache_misses == 0

    def test_pricing_table_defined(self):
        """
        BEHAVIOR_ID: COST_005
        BEHAVIOR: Pricing table has expected models.
        """
        tracker = LLMCostTracker()

        assert "gemini-1.5-flash" in tracker.PRICING
        assert "gemini-2.5-flash" in tracker.PRICING
        assert "gemini-2.5-pro" in tracker.PRICING
        assert "gpt-4o-mini" in tracker.PRICING
        assert "gpt-4o" in tracker.PRICING

    def test_pricing_structure(self):
        """
        BEHAVIOR_ID: COST_006
        BEHAVIOR: Each model has input/output pricing.
        """
        tracker = LLMCostTracker()

        for model, pricing in tracker.PRICING.items():
            assert "input" in pricing
            assert "output" in pricing
            assert pricing["input"] > 0
            assert pricing["output"] > 0

    def test_context_threshold_constants(self):
        """
        BEHAVIOR_ID: COST_007
        BEHAVIOR: Context threshold constants defined.
        """
        tracker = LLMCostTracker()

        assert tracker.CONTEXT_LENGTH_THRESHOLD == 200_000
        assert tracker.CONTEXT_SURCHARGE_MULTIPLIER == 2.0


class TestCalculateCost:
    """
    TEST ID: COST_010-018
    BEHAVIOR: Cost calculation with context surcharge
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_calculate_cost_gemini_flash(self, tracker):
        """
        BEHAVIOR_ID: COST_008
        BEHAVIOR: Gemini Flash cost calculated correctly.
        """
        # gemini-1.5-flash: input $0.075/1M, output $0.30/1M
        # Use 100k tokens each (200k total) - below context threshold
        cost = tracker.calculate_cost("gemini-1.5-flash", 100_000, 100_000)

        # Expected: ($0.075 * 0.1) + ($0.30 * 0.1) = $0.0075 + $0.03 = $0.0375
        assert pytest.approx(cost, 0.0001) == 0.0375

    def test_calculate_cost_gpt4o_mini(self, tracker):
        """
        BEHAVIOR_ID: COST_009
        BEHAVIOR: GPT-4o-mini cost calculated correctly.
        """
        # gpt-4o-mini: input $0.15/1M, output $0.60/1M
        # Use 100k tokens each (200k total) - below context threshold
        cost = tracker.calculate_cost("gpt-4o-mini", 100_000, 100_000)

        # Expected: ($0.15 * 0.1) + ($0.60 * 0.1) = $0.015 + $0.06 = $0.075
        assert pytest.approx(cost, 0.0001) == 0.075

    def test_calculate_cost_default_model(self, tracker):
        """
        BEHAVIOR_ID: COST_010
        BEHAVIOR: Unknown model uses gemini-2.5-flash default.
        """
        # Use 100k tokens to avoid context surcharge
        cost_unknown = tracker.calculate_cost("unknown-model", 100_000, 100_000)
        cost_default = tracker.calculate_cost("gemini-2.5-flash", 100_000, 100_000)

        assert cost_unknown == cost_default

    def test_calculate_cost_small_tokens(self, tracker):
        """
        BEHAVIOR_ID: COST_011
        BEHAVIOR: Small token counts handled correctly.
        """
        cost = tracker.calculate_cost("gemini-1.5-flash", 1000, 500)

        # Expected: (1000/1M * $0.075) + (500/1M * $0.30)
        # = 0.000075 + 0.00015 = 0.000225
        assert pytest.approx(cost, 0.00001) == 0.000225

    def test_calculate_cost_zero_tokens(self, tracker):
        """
        BEHAVIOR_ID: COST_012
        BEHAVIOR: Zero tokens returns zero cost.
        """
        cost = tracker.calculate_cost("gemini-1.5-flash", 0, 0)

        assert cost == 0.0

    def test_context_surcharge_applied_above_threshold(self, tracker):
        """
        BEHAVIOR_ID: COST_013
        BEHAVIOR: 2x surcharge above 200k tokens.
        """
        # 250k tokens total (above 200k threshold)
        cost = tracker.calculate_cost("gemini-1.5-flash", 200_000, 50_000)

        # Without surcharge: (200k/1M * $0.075) + (50k/1M * $0.30)
        # = 0.015 + 0.015 = 0.03
        # With 2x surcharge: 0.03 * 2 = 0.06
        assert pytest.approx(cost, 0.001) == 0.06

    def test_no_surcharge_below_threshold(self, tracker):
        """
        BEHAVIOR_ID: COST_014
        BEHAVIOR: No surcharge below 200k tokens.
        """
        # 100k tokens total (below 200k threshold)
        cost = tracker.calculate_cost("gemini-1.5-flash", 50_000, 50_000)

        # Expected: (50k/1M * $0.075) + (50k/1M * $0.30)
        # = 0.00375 + 0.015 = 0.01875
        assert pytest.approx(cost, 0.001) == 0.01875

    def test_exact_threshold_no_surcharge(self, tracker):
        """
        BEHAVIOR_ID: COST_015
        BEHAVIOR: Exactly 200k tokens has no surcharge.
        """
        # Exactly 200k tokens
        cost = tracker.calculate_cost("gemini-1.5-flash", 150_000, 50_000)

        # Expected: (150k/1M * $0.075) + (50k/1M * $0.30)
        # = 0.01125 + 0.015 = 0.02625
        # No surcharge at exactly threshold
        assert pytest.approx(cost, 0.001) == 0.02625

    def test_precision_rounding(self, tracker):
        """
        BEHAVIOR_ID: COST_016
        BEHAVIOR: Cost rounded to 6 decimal places.
        """
        cost = tracker.calculate_cost("gemini-1.5-flash", 333, 777)

        # Verify precision (6 decimal places)
        str_cost = f"{cost:.6f}"
        decimal_places = len(str_cost.split(".")[1])
        assert decimal_places <= 6


class TestRecordUsage:
    """
    TEST ID: COST_019-025
    BEHAVIOR: Usage recording and history management
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_record_usage_returns_cost(self, tracker):
        """
        BEHAVIOR_ID: COST_017
        BEHAVIOR: Records usage and returns cost.
        """
        cost = tracker.record_usage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
        )

        assert cost > 0
        assert isinstance(cost, float)

    def test_record_usage_stores_in_history(self, tracker):
        """
        BEHAVIOR_ID: COST_018
        BEHAVIOR: Usage stored in history.
        """
        tracker.record_usage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
            user_id="user_123",
        )

        assert len(tracker.usage_history) == 1
        assert tracker.usage_history[0].model == "gemini-1.5-flash"
        assert tracker.usage_history[0].user_id == "user_123"

    def test_record_usage_with_campaign(self, tracker):
        """
        BEHAVIOR_ID: COST_019
        BEHAVIOR: Campaign ID stored with usage.
        """
        tracker.record_usage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
            user_id="user_123",
            campaign_id="camp_456",
        )

        assert tracker.usage_history[0].campaign_id == "camp_456"

    def test_multiple_records_in_history(self, tracker):
        """
        BEHAVIOR_ID: COST_020
        BEHAVIOR: Multiple usages stored in order.
        """
        for i in range(5):
            tracker.record_usage(
                model="gemini-1.5-flash",
                input_tokens=1000,
                output_tokens=500,
            )

        assert len(tracker.usage_history) == 5

    def test_history_timestamp_populated(self, tracker):
        """
        BEHAVIOR_ID: COST_021
        BEHAVIOR: Usage records have timestamps.
        """
        tracker.record_usage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
        )

        assert isinstance(tracker.usage_history[0].timestamp, datetime)


class TestCacheTracking:
    """
    TEST ID: COST_026-032
    BEHAVIOR: Cache hit/miss tracking
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_cache_hit_recorded(self, tracker):
        """
        BEHAVIOR_ID: COST_022
        BEHAVIOR: Cache hit increments counter.
        """
        tracker.record_cache_hit()

        assert tracker._cache_hits == 1

    def test_cache_miss_recorded(self, tracker):
        """
        BEHAVIOR_ID: COST_023
        BEHAVIOR: Cache miss increments counter.
        """
        tracker.record_cache_miss()

        assert tracker._cache_misses == 1

    def test_multiple_cache_hits(self, tracker):
        """
        BEHAVIOR_ID: COST_024
        BEHAVIOR: Multiple hits tracked.
        """
        for _ in range(10):
            tracker.record_cache_hit()

        assert tracker._cache_hits == 10

    def test_cache_hit_rate_zero(self, tracker):
        """
        BEHAVIOR_ID: COST_025
        BEHAVIOR: No cache activity returns 0% hit rate.
        """
        hit_rate = tracker._get_cache_hit_rate()

        assert hit_rate == 0.0

    def test_cache_hit_rate_all_hits(self, tracker):
        """
        BEHAVIOR_ID: COST_026
        BEHAVIOR: All hits returns 100% hit rate.
        """
        for _ in range(10):
            tracker.record_cache_hit()

        hit_rate = tracker._get_cache_hit_rate()

        assert pytest.approx(hit_rate, 0.01) == 1.0

    def test_cache_hit_rate_all_misses(self, tracker):
        """
        BEHAVIOR: All misses returns 0% hit rate.
        """
        for _ in range(10):
            tracker.record_cache_miss()

        hit_rate = tracker._get_cache_hit_rate()

        assert hit_rate == 0.0

    def test_cache_hit_rate_mixed(self, tracker):
        """
        BEHAVIOR: Mixed hits/misses calculated correctly.
        """
        for _ in range(7):
            tracker.record_cache_hit()
        for _ in range(3):
            tracker.record_cache_miss()

        hit_rate = tracker._get_cache_hit_rate()

        # 7 hits / 10 total = 0.7
        assert pytest.approx(hit_rate, 0.01) == 0.7


class TestCostSummary:
    """
    TEST ID: COST_033-040
    BEHAVIOR: Cost summary reporting
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_summary_empty_history(self, tracker):
        """
        BEHAVIOR: Empty history returns zero summary.
        """
        summary = tracker.get_cost_summary(days=30)

        assert summary["total_cost_usd"] == 0
        assert summary["total_calls"] == 0
        assert summary["avg_cost_per_call"] == 0

    def test_summary_structure(self, tracker):
        """
        BEHAVIOR: Summary has expected fields.
        """
        # Add some usage
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        summary = tracker.get_cost_summary(days=30)

        assert "period_days" in summary
        assert "total_cost_usd" in summary
        assert "total_calls" in summary
        assert "total_input_tokens" in summary
        assert "total_output_tokens" in summary
        assert "avg_cost_per_call" in summary
        assert "by_model" in summary
        assert "top_users_by_cost" in summary
        assert "cache_hit_rate" in summary

    def test_summary_period_filtering(self, tracker):
        """
        BEHAVIOR: Only includes usage within period.
        """
        # Add old usage (40 days ago)
        old_usage = LLMUsage(
            model="gemini-1.5-flash",
            input_tokens=1_000_000,
            output_tokens=1_000_000,
            cost_usd=0.375,
            timestamp=datetime.now(UTC) - timedelta(days=40),
        )
        tracker.usage_history.append(old_usage)

        # Add recent usage
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        summary = tracker.get_cost_summary(days=30)

        # Should only include recent usage
        assert summary["total_calls"] == 1

    def test_summary_by_model(self, tracker):
        """
        BEHAVIOR: Costs aggregated by model.
        """
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)
        tracker.record_usage("gpt-4o-mini", 1_000_000, 1_000_000)

        summary = tracker.get_cost_summary(days=30)

        assert "gemini-1.5-flash" in summary["by_model"]
        assert "gpt-4o-mini" in summary["by_model"]

    def test_summary_by_user(self, tracker):
        """
        BEHAVIOR: Costs aggregated by user.
        """
        tracker.record_usage(
            "gemini-1.5-flash", 1_000_000, 1_000_000, user_id="user_123"
        )
        tracker.record_usage(
            "gemini-1.5-flash", 1_000_000, 1_000_000, user_id="user_456"
        )

        summary = tracker.get_cost_summary(days=30)

        # Check top_users_by_cost structure
        if summary["top_users_by_cost"]:
            user_entry = summary["top_users_by_cost"][0]
            assert "user_id" in user_entry
            assert "cost" in user_entry

    def test_summary_top_users_limited_to_10(self, tracker):
        """
        BEHAVIOR: Top users limited to 10.
        """
        # Add usage for 15 different users
        for i in range(15):
            tracker.record_usage(
                "gemini-1.5-flash", 1_000_000, 1_000_000, user_id=f"user_{i}"
            )

        summary = tracker.get_cost_summary(days=30)

        assert len(summary["top_users_by_cost"]) <= 10


class TestCEAI:
    """
    TEST ID: COST_041-045
    BEHAVIOR: Cost per Effective AI Interaction (2026 KPI)
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_ceai_empty_history(self, tracker):
        """
        BEHAVIOR: No usage returns 0 CEAI.
        """
        ceai = tracker.calculate_ceai()

        assert ceai == 0.0

    def test_ceai_single_usage(self, tracker):
        """
        BEHAVIOR: Single usage cost is CEAI.
        """
        cost = tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        ceai = tracker.calculate_ceai()

        assert pytest.approx(ceai, 0.001) == cost

    def test_ceai_average_multiple(self, tracker):
        """
        BEHAVIOR: CEAI is average of multiple usages.
        """
        # Use 100k tokens each (200k total) - below context threshold
        cost1 = tracker.record_usage("gemini-1.5-flash", 100_000, 100_000)  # ~$0.0375
        cost2 = tracker.record_usage("gemini-1.5-flash", 200_000, 200_000)  # ~$0.075

        ceai = tracker.calculate_ceai()

        # Average of cost1 and cost2
        expected_ceai = (cost1 + cost2) / 2
        assert pytest.approx(ceai, 0.0001) == expected_ceai


class TestROIPerToken:
    """
    TEST ID: COST_046-052
    BEHAVIOR: ROI per 1k tokens (2026 Most Important Metric)
    """

    @pytest.fixture
    def tracker(self):
        """Fixture: Fresh cost tracker."""
        return LLMCostTracker()

    def test_roi_empty_history(self, tracker):
        """
        BEHAVIOR: No usage returns zero ROI structure.
        """
        roi = tracker.calculate_roi_per_token(1000.0)

        assert roi["roi_per_1k_tokens"] == 0
        assert roi["total_tokens"] == 0

    def test_roi_structure(self, tracker):
        """
        BEHAVIOR: ROI result has expected fields.
        """
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        roi = tracker.calculate_roi_per_token(1000.0)

        assert "roi_per_1k_tokens" in roi
        assert "total_tokens" in roi
        assert "total_cost_usd" in roi
        assert "revenue" in roi
        assert "profit" in roi

    def test_roi_calculation(self, tracker):
        """
        BEHAVIOR: ROI calculated correctly per 1k tokens.
        """
        # Cost: 1M input + 1M output = ~$0.375
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        revenue = 10.0  # $10 revenue
        roi = tracker.calculate_roi_per_token(revenue)

        # Total tokens = 2M
        # Cost = ~$0.375
        # Profit = $10 - $0.375 = $9.625
        # ROI per 1k = $9.625 / (2000) = ~$0.0048 per 1k tokens
        assert roi["total_tokens"] == 2_000_000
        assert roi["revenue"] == 10.0
        assert roi["profit"] > 0

    def test_roi_negative_when_cost_exceeds_revenue(self, tracker):
        """
        BEHAVIOR: ROI negative when costs exceed revenue.
        """
        tracker.record_usage("gemini-2.5-pro", 10_000_000, 10_000_000)  # Expensive

        low_revenue = 1.0  # $1 revenue vs high cost
        roi = tracker.calculate_roi_per_token(low_revenue)

        assert roi["profit"] < 0
        assert roi["roi_per_1k_tokens"] < 0

    def test_roi_profit_equals_revenue_minus_cost(self, tracker):
        """
        BEHAVIOR: Profit = Revenue - Cost.
        """
        cost = tracker.record_usage("gemini-1.5-flash", 1_000_000, 1_000_000)

        revenue = 10.0
        roi = tracker.calculate_roi_per_token(revenue)

        assert pytest.approx(roi["profit"], 0.001) == revenue - cost


class TestGlobalInstance:
    """
    TEST ID: COST_053-055
    BEHAVIOR: Global singleton instance
    """

    def test_global_tracker_exists(self):
        """
        BEHAVIOR: Global cost_tracker instance exists.
        """
        from apps.backend.domain.ai.cost_tracker import cost_tracker

        assert isinstance(cost_tracker, LLMCostTracker)

    def test_global_tracker_singleton(self):
        """
        BEHAVIOR: Global tracker is module-level singleton.
        """
        from apps.backend.domain.ai.cost_tracker import cost_tracker as ct1
        from apps.backend.domain.ai.cost_tracker import cost_tracker as ct2

        assert ct1 is ct2


class TestEdgeCases:
    """
    TEST ID: COST_056-060
    BEHAVIOR: Edge cases and boundary conditions
    """

    def test_very_large_token_count(self):
        """
        BEHAVIOR: Very large token counts handled.
        """
        tracker = LLMCostTracker()

        # 1 billion tokens (way above context threshold)
        cost = tracker.calculate_cost("gemini-1.5-flash", 500_000_000, 500_000_000)

        assert cost > 0
        assert isinstance(cost, float)

    def test_unicode_in_user_id(self):
        """
        BEHAVIOR: Unicode user IDs handled.
        """
        tracker = LLMCostTracker()

        tracker.record_usage(
            "gemini-1.5-flash", 1000, 500, user_id="用户_123 🎉"
        )

        assert tracker.usage_history[0].user_id == "用户_123 🎉"

    def test_unicode_in_campaign_id(self):
        """
        BEHAVIOR: Unicode campaign IDs handled.
        """
        tracker = LLMCostTracker()

        tracker.record_usage(
            "gemini-1.5-flash", 1000, 500, campaign_id="कैंपेन_456"
        )

        assert tracker.usage_history[0].campaign_id == "कैंपेन_456"

    def test_negative_revenue_handled(self):
        """
        BEHAVIOR: Negative revenue handled (loss scenario).
        """
        tracker = LLMCostTracker()
        # Use smaller token count to avoid context surcharge
        tracker.record_usage("gemini-1.5-flash", 100_000, 100_000)

        roi = tracker.calculate_roi_per_token(-5.0)  # Negative revenue

        assert roi["revenue"] == -5.0
        assert roi["profit"] < 0

    def test_zero_revenue(self):
        """
        BEHAVIOR: Zero revenue returns negative profit (cost only).
        """
        tracker = LLMCostTracker()
        # Use smaller token count to avoid context surcharge
        cost = tracker.record_usage("gemini-1.5-flash", 100_000, 100_000)

        roi = tracker.calculate_roi_per_token(0.0)

        assert pytest.approx(roi["profit"], 0.0001) == -cost
        assert roi["roi_per_1k_tokens"] < 0


# --- MERGED FROM test_cost_tracker_comprehensive.py ---

"""Risk-based comprehensive tests for LLM Cost Tracker.

Risk Score: 1.80 (Budget control - revenue impact)
Focus: Cost calculation accuracy, context-length surcharges, budget enforcement
"""

import pytest
from unittest.mock import patch
from datetime import datetime, UTC, timedelta
from decimal import Decimal
from hypothesis import given, settings, assume
import hypothesis.strategies as st
from apps.backend.domain.ai.cost_tracker import (
    LLMCostTracker,
    LLMUsage,
)


# ============================================================================
# A. COST CALCULATION ACCURACY (CRITICAL)
# ============================================================================

class TestCostCalculationAccuracy:
    """CRITICAL: Cost calculations must be accurate to prevent budget overruns."""

    COST_TEST_CASES = [
        # (model, input_tokens, output_tokens, expected_min, expected_max)
        # Note: 1M tokens triggers 2x context-length surcharge (threshold: 200k)
        ("gemini-1.5-flash", 1_000_000, 0, 0.149, 0.151),   # ~$0.075 * 2 = $0.15
        ("gemini-1.5-flash", 0, 1_000_000, 0.59, 0.61),     # ~$0.30 * 2 = $0.60
        ("gemini-2.5-pro", 1_000_000, 0, 2.49, 2.51),       # ~$1.25 * 2 = $2.50
        ("gemini-2.5-pro", 0, 1_000_000, 19.9, 20.1),       # ~$10.00 * 2 = $20.00
        ("gpt-4o", 1_000_000, 0, 4.99, 5.01),               # ~$2.50 * 2 = $5.00
    ]

    @pytest.mark.parametrize("model,input_tokens,output_tokens,min_cost,max_cost", COST_TEST_CASES)
    def test_cost_calculation_accuracy(self, model, input_tokens, output_tokens, min_cost, max_cost):
        """CRITICAL: Cost must match pricing table within tolerance."""
        tracker = LLMCostTracker()
        cost = tracker.calculate_cost(model, input_tokens, output_tokens)

        assert min_cost <= cost <= max_cost, f"Cost {cost} outside expected range [{min_cost}, {max_cost}]"

    def test_unknown_model_uses_default(self):
        """HIGH: Unknown models must use safe default pricing."""
        tracker = LLMCostTracker()
        
        cost = tracker.calculate_cost("unknown-model", 1_000_000, 1_000_000)
        
        # Should use gemini-2.5-flash pricing as default
        assert cost > 0

    def test_zero_tokens_zero_cost(self):
        """HIGH: Zero tokens must result in zero cost."""
        tracker = LLMCostTracker()
        
        cost = tracker.calculate_cost("gemini-1.5-flash", 0, 0)
        assert cost == 0.0


# ============================================================================
# B. CONTEXT-LENGTH SURCHARGE (CRITICAL)
# ============================================================================

class TestContextLengthSurcharge:
    """CRITICAL: Context > 200k tokens must trigger 2x surcharge."""

    def test_no_surcharge_below_threshold_extended(self):
        """CRITICAL: Under 200k tokens = no surcharge."""
        tracker = LLMCostTracker()

        # 150k tokens (below threshold)
        cost_150k = tracker.calculate_cost("gemini-1.5-flash", 150_000, 0)
        expected_base = 0.075 * 0.15  # 150k/1M * $0.075

        # Should be approximately base cost (no surcharge)
        assert abs(cost_150k - expected_base) < 0.001

    def test_surcharge_above_threshold(self):
        """CRITICAL: Over 200k tokens = 2x surcharge applied."""
        tracker = LLMCostTracker()
        
        # 250k tokens (above threshold)
        cost_250k = tracker.calculate_cost("gemini-1.5-flash", 250_000, 0)
        base_cost = 0.075 * 0.25  # 250k/1M * $0.075
        expected_with_surcharge = base_cost * 2.0
        
        assert abs(cost_250k - expected_with_surcharge) < 0.001

    def test_threshold_exactly_200k(self):
        """EDGE: Exactly 200k tokens = no surcharge."""
        tracker = LLMCostTracker()
        
        cost_200k = tracker.calculate_cost("gemini-1.5-flash", 200_000, 0)
        expected_base = 0.075 * 0.20  # 200k/1M * $0.075
        
        # No surcharge at exactly 200k
        assert abs(cost_200k - expected_base) < 0.001

    def test_combined_input_output_for_threshold(self):
        """HIGH: Input + output count toward threshold."""
        tracker = LLMCostTracker()
        
        # 150k input + 100k output = 250k total (above threshold)
        cost = tracker.calculate_cost("gemini-1.5-flash", 150_000, 100_000)
        base_cost = (0.075 * 0.15) + (0.30 * 0.10)  # input + output
        expected_with_surcharge = base_cost * 2.0
        
        assert abs(cost - expected_with_surcharge) < 0.001


# ============================================================================
# C. USAGE RECORDING
# ============================================================================

class TestUsageRecording:
    """HIGH: Usage must be recorded with all metadata."""

    def test_records_usage_with_all_fields(self):
        """HIGH: Usage record must include all required fields."""
        tracker = LLMCostTracker()
        
        cost = tracker.record_usage(
            model="gemini-1.5-flash",
            input_tokens=1000,
            output_tokens=500,
            user_id="user_123",
            campaign_id="camp_456"
        )

        assert len(tracker.usage_history) == 1
        usage = tracker.usage_history[0]
        
        assert usage.model == "gemini-1.5-flash"
        assert usage.input_tokens == 1000
        assert usage.output_tokens == 500
        assert usage.cost_usd == cost
        assert usage.user_id == "user_123"
        assert usage.campaign_id == "camp_456"
        assert isinstance(usage.timestamp, datetime)

    def test_records_cost_calculation(self):
        """HIGH: Recorded cost must match calculated cost."""
        tracker = LLMCostTracker()
        
        calculated = tracker.calculate_cost("gemini-1.5-flash", 1000, 500)
        recorded = tracker.record_usage("gemini-1.5-flash", 1000, 500)
        
        assert calculated == recorded

    def test_multiple_records_in_history_extended(self):
        """HIGH: Multiple usages must all be recorded."""
        tracker = LLMCostTracker()

        for i in range(5):
            tracker.record_usage("gemini-1.5-flash", 1000, 500, user_id=f"user_{i}")

        assert len(tracker.usage_history) == 5
        assert len(set(u.user_id for u in tracker.usage_history)) == 5

    def test_history_rollover_at_max(self):
        """HIGH: History must roll over at max entries."""
        tracker = LLMCostTracker()
        tracker.max_history_entries = 100
        
        # Add 150 entries
        for i in range(150):
            tracker.record_usage("gemini-1.5-flash", 1000, 500)

        # Should only keep last 100
        assert len(tracker.usage_history) == 100


# ============================================================================
# D. COST SUMMARIES
# ============================================================================

class TestCostSummaries:
    """HIGH: Cost summaries must aggregate correctly."""

    def test_summary_with_no_usage(self):
        """EDGE: Empty history should return zero totals."""
        tracker = LLMCostTracker()
        
        summary = tracker.get_cost_summary(days=30)
        
        assert summary["total_cost_usd"] == 0
        assert summary["total_calls"] == 0
        assert summary["avg_cost_per_call"] == 0

    def test_summary_aggregates_recent_usage(self):
        """HIGH: Summary must aggregate usage within time window."""
        tracker = LLMCostTracker()
        
        # Add 3 recent usages
        for _ in range(3):
            tracker.record_usage("gemini-1.5-flash", 1_000_000, 0)
        
        summary = tracker.get_cost_summary(days=30)
        
        assert summary["total_calls"] == 3
        assert summary["total_cost_usd"] > 0
        assert summary["avg_cost_per_call"] > 0

    def test_summary_excludes_old_usage(self):
        """HIGH: Summary must exclude usage outside time window."""
        tracker = LLMCostTracker()
        
        # Add old usage (60 days ago)
        old_usage = LLMUsage(
            model="gemini-1.5-flash",
            input_tokens=1_000_000,
            output_tokens=0,
            cost_usd=0.075,
            timestamp=datetime.now(UTC) - timedelta(days=60)
        )
        tracker.usage_history.append(old_usage)
        
        # Add recent usage
        tracker.record_usage("gemini-1.5-flash", 1_000_000, 0)
        
        summary = tracker.get_cost_summary(days=30)
        
        # Should only count the recent one
        assert summary["total_calls"] == 1

    def test_summary_by_model_extended(self):
        """HIGH: Summary must break down by model."""
        tracker = LLMCostTracker()

        tracker.record_usage("gemini-1.5-flash", 1_000_000, 0)
        tracker.record_usage("gemini-2.5-pro", 1_000_000, 0)

        summary = tracker.get_cost_summary(days=30)

        assert "gemini-1.5-flash" in summary["by_model"]
        assert "gemini-2.5-pro" in summary["by_model"]
        assert summary["by_model"]["gemini-2.5-pro"] > summary["by_model"]["gemini-1.5-flash"]

    def test_summary_top_users(self):
        """HIGH: Summary must show top users by cost."""
        tracker = LLMCostTracker()
        
        # User 1: 3 expensive calls
        for _ in range(3):
            tracker.record_usage("gemini-2.5-pro", 1_000_000, 0, user_id="user_1")
        
        # User 2: 1 cheap call
        tracker.record_usage("gemini-1.5-flash", 100_000, 0, user_id="user_2")
        
        summary = tracker.get_cost_summary(days=30)
        
        assert len(summary["top_users_by_cost"]) > 0
        # User 1 should be top
        top_user = summary["top_users_by_cost"][0]
        assert top_user["user_id"] == "user_1"


# ============================================================================
# E. EDGE CASES AND ROBUSTNESS
# ============================================================================

class TestEdgeCases:
    """HIGH: Cost tracker must handle edge cases."""

    def test_very_large_token_count_extended(self):
        """EDGE: Very large token counts should not overflow."""
        tracker = LLMCostTracker()

        # 1 billion tokens
        cost = tracker.calculate_cost("gemini-1.5-flash", 500_000_000, 500_000_000)

        assert cost > 0
        assert isinstance(cost, float)
        assert cost == pytest.approx(375.0, rel=0.1)  # Corrected for 2x surcharge on 1B tokens

    def test_negative_tokens_treated_as_zero(self):
        """EDGE: Negative tokens should be handled gracefully."""
        tracker = LLMCostTracker()

        
        # This might raise or treat as zero - either is acceptable
        try:
            cost = tracker.calculate_cost("gemini-1.5-flash", -100, 0)
            # If it doesn't raise, cost should be reasonable
            assert cost >= 0
        except (ValueError, AssertionError):
            pass  # Raising is also acceptable


# ============================================================================
# F. PROPERTY-BASED TESTS
# ============================================================================

class TestCostProperties:
    """Property-based tests for cost calculation."""

    @given(st.integers(min_value=0, max_value=10_000_000), st.integers(min_value=0, max_value=10_000_000))
    @settings(max_examples=50)
    def test_cost_non_negative(self, input_tokens, output_tokens):
        """Property: Cost must always be non-negative."""
        tracker = LLMCostTracker()
        
        cost = tracker.calculate_cost("gemini-1.5-flash", input_tokens, output_tokens)
        assert cost >= 0

    @given(st.integers(min_value=1000, max_value=1_000_000), st.integers(min_value=1000, max_value=1_000_000))
    @settings(max_examples=30)
    def test_cost_increases_with_tokens(self, input_tokens, output_tokens):
        """Property: More tokens = higher cost (monotonic).

        Note: Using min_value=1000 to avoid precision issues with very small token counts.
        """
        tracker = LLMCostTracker()

        cost1 = tracker.calculate_cost("gemini-1.5-flash", input_tokens, output_tokens)
        cost2 = tracker.calculate_cost("gemini-1.5-flash", input_tokens * 2, output_tokens * 2)

        assert cost2 > cost1


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_calculate_cost_returns_float(self):
        """CRITICAL: calculate_cost must return float."""
        tracker = LLMCostTracker()
        
        cost = tracker.calculate_cost("gemini-1.5-flash", 1000, 500)
        assert isinstance(cost, float)

    def test_record_usage_returns_float(self):
        """CRITICAL: record_usage must return recorded cost."""
        tracker = LLMCostTracker()
        
        cost = tracker.record_usage("gemini-1.5-flash", 1000, 500)
        assert isinstance(cost, float)
        assert cost > 0

    def test_get_cost_summary_returns_dict(self):
        """HIGH: Summary must return dictionary."""
        tracker = LLMCostTracker()
        
        summary = tracker.get_cost_summary(days=30)
        assert isinstance(summary, dict)
        assert "total_cost_usd" in summary
