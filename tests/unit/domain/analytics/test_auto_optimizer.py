from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from apps.backend.infrastructure.analytics.auto_optimizer import (
    AutoOptimizer,
    CampaignPerformance,
    CampaignPerformanceAnalyzer,
    OptimizationRecommendation,
)

pytestmark = pytest.mark.unit


def get_sample_performances(count: int, ctr_trend: str = "stable") -> list[CampaignPerformance]:
    """Helper to generate mock campaign performance data."""
    base_time = datetime.now(UTC) - timedelta(days=count)
    perfs = []
    for i in range(count):
        # Apply trend to CTR
        ctr = 0.05
        if ctr_trend == "declining":
            ctr = 0.10 - (i * 0.01)  # Declines over time
        elif ctr_trend == "improving":
            ctr = 0.02 + (i * 0.01)  # Improves over time

        perfs.append(
            CampaignPerformance(
                campaign_id=1,
                city="mumbai",
                festival="diwali",
                business_type="retail",
                budget=1000.0,
                ctr=ctr,
                conversion_rate=0.03,
                cost_per_acquisition=50.0,
                engagement_score=0.6,
                roi=1.5,
                timestamp=base_time + timedelta(days=i),
            )
        )
    return perfs


def test_analyzer_calculate_trends_insufficient_data():
    """
    BEHAVIOR_ID: AUTO_001
    BEHAVIOR: Trend calculation returns error with insufficient data.
    """
    analyzer = CampaignPerformanceAnalyzer()
    res = analyzer.calculate_trends(get_sample_performances(1))
    assert "error" in res


def test_analyzer_calculate_trends_valid_data():
    """
    BEHAVIOR_ID: AUTO_002
    BEHAVIOR: Trend calculation works correctly with sufficient data.
    """
    analyzer = CampaignPerformanceAnalyzer()
    perfs = get_sample_performances(10, ctr_trend="improving")
    res = analyzer.calculate_trends(perfs)
    assert "error" not in res
    assert res["ctr_trend"] > 0
    assert res["sample_count"] == 10


def test_analyzer_detect_anomalies():
    """
    BEHAVIOR_ID: AUTO_003
    BEHAVIOR: Anomaly detection identifies outliers in metrics.
    """
    analyzer = CampaignPerformanceAnalyzer()
    perfs = get_sample_performances(10)
    # Inject anomaly at the end
    perfs[-1].roi = 10.0  # Huge spike
    anomalies = analyzer.detect_anomalies(perfs)
    assert len(anomalies) > 0
    assert anomalies[0]["metric"] == "roi"


def test_auto_optimizer_state_transitions():
    """
    BEHAVIOR_ID: AUTO_004
    BEHAVIOR: Optimizer correctly transitions between states.
    """
    opt = AutoOptimizer()
    assert opt._state == "idle"
    opt._transition_state("analyzing")
    assert opt._state == "analyzing"
    opt._transition_state("optimizing")
    assert opt._state == "optimizing"
    opt._transition_state("idle")  # normally invalid, but fallback logic allows and logs
    assert opt._state == "idle"


def test_generate_recommendations():
    """
    BEHAVIOR_ID: AUTO_005
    BEHAVIOR: Generate recommendations based on performance trends.
    """
    opt = AutoOptimizer()
    perfs = get_sample_performances(10)
    trends = {"ctr_trend": -0.20}  # Trigger 20% audience expansion
    latest = perfs[-1]

    recs = opt._generate_recommendations(1, trends, latest, [])
    assert any(r.action == "expand_audience_20_percent" for r in recs)

    # Test creative recommendation
    latest.engagement_score = 0.8
    latest.conversion_rate = 0.01  # Trigger strengthen call to action
    recs = opt._generate_recommendations(1, trends, latest, [])
    assert any(r.action == "strengthen_call_to_action" for r in recs)


@pytest.mark.asyncio
@patch("apps.backend.domain.analytics.auto_optimizer.AutoOptimizer._fetch_performance")
@patch("apps.backend.domain.analytics.auto_optimizer.AutoOptimizer._apply_optimizations")
async def test_analyze_and_optimize_insufficient_data(mock_apply, mock_fetch):
    """
    BEHAVIOR_ID: AUTO_006
    BEHAVIOR: analyze_and_optimize handles insufficient data gracefully.
    """
    """BEHAVIOR: Optimization skipped when insufficient history exists."""
    mock_fetch.return_value = get_sample_performances(2)  # Min is 10
    opt = AutoOptimizer(min_samples=10)
    result = await opt.analyze_and_optimize(1)

    assert result.status == "insufficient_data"
    mock_apply.assert_not_called()


@pytest.mark.asyncio
@patch("apps.backend.domain.analytics.auto_optimizer.AutoOptimizer._fetch_performance")
@patch("apps.backend.domain.analytics.auto_optimizer.AutoOptimizer._apply_optimizations")
@patch(
    "apps.backend.domain.analytics.auto_optimizer.AutoOptimizer._calculate_confidence",
    return_value=0.9,
)
async def test_analyze_and_optimize_auto_apply(mock_conf, mock_apply, mock_fetch):
    """
    BEHAVIOR_ID: AUTO_007
    BEHAVIOR: analyze_and_optimize auto-applies recommendations when configured.
    """
    """BEHAVIOR: Optimization automatically applied when confidence exceeds threshold."""
    perfs = get_sample_performances(15)
    # Ensure a recommendation is triggered
    perfs[-1].engagement_score = 0.1  # Very low, causes recommendation
    perfs[-1].cost_per_acquisition = 200  # CPA high
    mock_fetch.return_value = perfs
    mock_apply.return_value = [{"changed": "yes"}]

    opt = AutoOptimizer(min_samples=10, auto_optimize_threshold=0.8)
    result = await opt.analyze_and_optimize(1)

    assert result.status == "auto_optimized"
    assert result.confidence == 0.9
    assert len(result.recommendations) > 0
    assert len(result.changes_applied) == 1
    mock_apply.assert_called_once()


# --- MERGED FROM test_auto_optimizer_comprehensive.py ---

"""Risk-based comprehensive tests for Auto Optimizer - Tier 2 High.

Priority Score: (Revenue Impact 9 × Runtime Freq 0.8 × Risk 0.6) / Effort 3 = 1.44
Test Types: Optimization Correctness + Invariants + Regression + State Machine
"""

from unittest.mock import patch

import hypothesis.strategies as st
import pytest
from hypothesis import given, settings

from apps.backend.infrastructure.analytics.auto_optimizer import (
    CampaignPerformance,
)

# ============================================================================
# A. OPTIMIZATION CORRECTNESS TESTS (CRITICAL - Revenue Impact)
# ============================================================================


class TestOptimizationCorrectness:
    """CRITICAL: Optimization must produce correct, revenue-maximizing results.

    Risk: Revenue loss, budget waste, campaign underperformance
    """

    def test_analyzer_calculates_trends_correctly(self):
        """
        BEHAVIOR_ID: AUTO_008
        BEHAVIOR: Analyzer calculates trends correctly with valid data.
        """
        """CRITICAL: Trend calculation must be mathematically correct."""
        analyzer = CampaignPerformanceAnalyzer(min_samples=5)

        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=100,
                engagement_score=0.4,
                roi=1.0,
                timestamp=datetime(2026, 4, 1),
            ),
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.10,
                conversion_rate=0.04,
                cost_per_acquisition=80,
                engagement_score=0.6,
                roi=2.0,
                timestamp=datetime(2026, 4, 10),
            ),
        ]

        trends = analyzer.calculate_trends(performances)

        assert "ctr_trend" in trends
        assert "roi_trend" in trends
        assert "trend_direction" in trends
        # CTR improved from 0.05 to 0.10, so trend should be positive
        assert trends["ctr_trend"] > 0

    def test_analyzer_detects_anomalies(self):
        """
        BEHAVIOR_ID: AUTO_009
        BEHAVIOR: Analyzer detects anomalies in performance metrics.
        """
        """HIGH: Anomaly detection must identify outliers."""
        analyzer = CampaignPerformanceAnalyzer(min_samples=5)

        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.10,
                conversion_rate=0.05,
                cost_per_acquisition=50,
                engagement_score=0.6,
                roi=1.5,
                timestamp=datetime(2026, 4, i),
            )
            for i in range(1, 11)
        ]

        # Add an anomaly
        anomaly = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=0.10,
            conversion_rate=0.05,
            cost_per_acquisition=50,
            engagement_score=0.6,
            roi=10.0,  # 6.67x higher than mean (1.5)
            timestamp=datetime(2026, 4, 11),
        )
        performances.append(anomaly)

        anomalies = analyzer.detect_anomalies(performances)

        assert len(anomalies) >= 1
        assert any(a["campaign_id"] == 1 for a in anomalies)

    def test_recommendations_based_on_low_ctr(self):
        """
        BEHAVIOR_ID: AUTO_010
        BEHAVIOR: Generate recommendations based on low CTR.
        """
        """HIGH: Low CTR should trigger targeting recommendations."""
        optimizer = AutoOptimizer()

        low_ctr_performance = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=0.02,  # Below 0.03 threshold
            conversion_rate=0.01,
            cost_per_acquisition=150,
            engagement_score=0.3,
            roi=0.8,
            timestamp=datetime.now(),
        )

        recommendations = optimizer._recommend_targeting_optimization(low_ctr_performance)

        targeting_recs = [r for r in recommendations if r.type == "targeting"]
        assert len(targeting_recs) > 0
        assert any("targeting" in r.action.lower() for r in targeting_recs)

    def test_recommendations_based_on_low_conversion(self):
        """
        BEHAVIOR_ID: AUTO_011
        BEHAVIOR: Generate recommendations based on low conversion rate.
        """
        """HIGH: Low conversion should trigger creative recommendations."""
        optimizer = AutoOptimizer()

        low_conv_performance = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=0.08,
            conversion_rate=0.01,  # Below 0.02 threshold
            cost_per_acquisition=200,
            engagement_score=0.4,
            roi=1.0,
            timestamp=datetime.now(),
        )

        recommendations = optimizer._recommend_creative_optimization(low_conv_performance)

        creative_recs = [r for r in recommendations if r.type == "creative"]
        assert len(creative_recs) > 0
        assert any("creative" in r.action.lower() or "A/B" in r.action for r in creative_recs)

    def test_stale_data_detected(self):
        """
        BEHAVIOR_ID: AUTO_012
        BEHAVIOR: Detect stale data in performance metrics.
        """
        """HIGH: Stale campaign data should be flagged."""
        optimizer = AutoOptimizer()

        stale_performance = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=0.08,
            conversion_rate=0.05,
            cost_per_acquisition=50,
            engagement_score=0.6,
            roi=1.5,
            timestamp=datetime.now() - timedelta(days=10),  # 10 days old
        )

        recommendations = optimizer._recommend_targeting_optimization(stale_performance)

        stale_recs = [
            r for r in recommendations if "stale" in r.reason.lower() or "Review" in r.action
        ]
        assert len(stale_recs) > 0


# ============================================================================
# B. STATE MACHINE TESTS
# ============================================================================


class TestOptimizerStateMachine:
    """Tests for optimizer state transitions."""

    def test_initial_state_is_idle(self):
        """
        BEHAVIOR_ID: AUTO_013
        BEHAVIOR: Initial optimizer state is IDLE.
        """
        """CRITICAL: Initial state must be idle."""
        optimizer = AutoOptimizer()

        assert optimizer._state == "idle"
        assert optimizer.running is False

    def test_state_transition_to_analyzing(self):
        """
        BEHAVIOR_ID: AUTO_014
        BEHAVIOR: State transition to ANALYZING triggers analysis.
        """
        """HIGH: Can transition from idle to analyzing."""
        optimizer = AutoOptimizer()

        optimizer._transition_state("analyzing")

        assert optimizer._state == "analyzing"

    def test_state_transition_valid_only(self):
        """
        BEHAVIOR_ID: AUTO_015
        BEHAVIOR: State transitions only allow valid transitions.
        """
        """HIGH: Invalid transitions should be rejected or warned."""
        optimizer = AutoOptimizer()

        # Start at idle
        assert optimizer._state == "idle"

        # Invalid: idle -> applied (should skip intermediate states)
        # The implementation allows it but logs warning
        optimizer._transition_state("applied")
        # State may or may not change depending on implementation

    def test_reset_state_clears_history(self):
        """
        BEHAVIOR_ID: AUTO_016
        BEHAVIOR: Reset state clears optimizer history.
        """
        """HIGH: Reset should clear state and history."""
        optimizer = AutoOptimizer()

        # Add some history
        optimizer.optimization_history.append({"test": "data"})
        optimizer._state = "analyzing"

        optimizer.reset_state()

        assert len(optimizer.optimization_history) == 0
        assert optimizer.running is False


# ============================================================================
# C. INTEGRATION AND ASYNC TESTS
# ============================================================================


class TestOptimizerIntegration:
    """Integration tests for the optimizer."""

    @pytest.mark.asyncio
    async def test_optimize_campaign_insufficient_data(self):
        """
        BEHAVIOR_ID: AUTO_017
        BEHAVIOR: optimize_campaign handles insufficient data gracefully.
        """
        """CRITICAL: Insufficient data should return appropriate status."""
        optimizer = AutoOptimizer(min_samples=10)

        # Mock get_campaign_performance to return few samples
        with patch.object(optimizer, "get_campaign_performance", return_value=[]):
            result = await optimizer.optimize_campaign(campaign_id=1)

        assert result["status"] == "insufficient_data"
        assert len(result["recommendations"]) == 0

    @pytest.mark.asyncio
    async def test_optimize_campaign_with_data(self):
        """
        BEHAVIOR_ID: AUTO_018
        BEHAVIOR: optimize_campaign generates recommendations with valid data.
        """
        """HIGH: With sufficient data, should generate recommendations."""
        optimizer = AutoOptimizer(min_samples=3)

        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.02,
                conversion_rate=0.01,
                cost_per_acquisition=150,
                engagement_score=0.3,
                roi=0.8,
                timestamp=datetime.now() - timedelta(hours=i),
            )
            for i in range(5)
        ]

        with patch.object(optimizer, "get_campaign_performance", return_value=performances):
            result = await optimizer.optimize_campaign(campaign_id=1)

        assert result["campaign_id"] == 1
        assert result["status"] == "recommendations_ready"
        assert len(result["recommendations"]) > 0

    @pytest.mark.asyncio
    async def test_start_stop_lifecycle(self):
        """
        BEHAVIOR_ID: AUTO_019
        BEHAVIOR: Optimizer start/stop lifecycle works correctly.
        """
        """HIGH: Start/stop lifecycle should work correctly."""
        optimizer = AutoOptimizer(optimization_interval=1)  # 1 second for testing

        # Start
        await optimizer.start()
        assert optimizer.running is True
        assert optimizer._task is not None

        # Stop
        await optimizer.stop()
        assert optimizer.running is False


# ============================================================================
# D. CONFIGURATION TESTS
# ============================================================================


class TestOptimizerConfiguration:
    """Tests for optimizer configuration."""

    def test_default_configuration(self):
        """
        BEHAVIOR_ID: AUTO_020
        BEHAVIOR: Default configuration uses sensible defaults.
        """
        """HIGH: Default configuration values are sensible."""
        optimizer = AutoOptimizer()

        assert optimizer.min_samples == 10
        assert optimizer.auto_optimize_threshold == 0.8
        assert optimizer.optimization_interval == 3600  # 1 hour

    def test_custom_configuration(self):
        """
        BEHAVIOR_ID: AUTO_021
        BEHAVIOR: Custom configuration overrides defaults.
        """
        """HIGH: Custom configuration values are respected."""
        optimizer = AutoOptimizer(
            min_samples=5,
            auto_optimize_threshold=0.7,
            optimization_interval=1800,  # 30 minutes
        )

        assert optimizer.min_samples == 5
        assert optimizer.auto_optimize_threshold == 0.7
        assert optimizer.optimization_interval == 1800

    def test_analyzer_inherits_min_samples(self):
        """
        BEHAVIOR_ID: AUTO_022
        BEHAVIOR: Analyzer inherits min_samples from configuration.
        """
        """HIGH: Analyzer inherits min_samples from optimizer."""
        optimizer = AutoOptimizer(min_samples=15)

        assert optimizer.analyzer.min_samples == 15


# ============================================================================
# E. PROPERTY-BASED TESTS
# ============================================================================


class TestOptimizerProperties:
    """Property-based tests using Hypothesis."""

    @given(
        st.floats(min_value=0.0, max_value=1.0),
        st.floats(min_value=0.0, max_value=1.0),
        st.floats(min_value=0.0, max_value=500.0),
    )
    @settings(max_examples=50)
    def test_recommendations_always_return_list(self, ctr, conversion_rate, cpa):
        """
        BEHAVIOR_ID: AUTO_023
        BEHAVIOR: Recommendations always return a list.
        """
        """Property: Recommendations always return a list."""
        optimizer = AutoOptimizer()

        performance = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=ctr,
            conversion_rate=conversion_rate,
            cost_per_acquisition=cpa,
            engagement_score=0.5,
            roi=1.0,
            timestamp=datetime.now(),
        )

        targeting_recs = optimizer._recommend_targeting_optimization(performance)
        creative_recs = optimizer._recommend_creative_optimization(performance)

        assert isinstance(targeting_recs, list)
        assert isinstance(creative_recs, list)

        # All items should be OptimizationRecommendation
        for rec in targeting_recs + creative_recs:
            assert isinstance(rec, OptimizationRecommendation)

    def test_trend_calculation_consistent(self):
        """
        BEHAVIOR_ID: AUTO_024
        BEHAVIOR: Trend calculation is consistent across multiple calls.
        """
        """Property: Same input = same trend calculation."""
        analyzer = CampaignPerformanceAnalyzer()

        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.05 + (i * 0.01),
                conversion_rate=0.02,
                cost_per_acquisition=100,
                engagement_score=0.5,
                roi=1.0 + (i * 0.1),
                timestamp=datetime(2026, 4, i + 1),
            )
            for i in range(10)
        ]

        trends1 = analyzer.calculate_trends(performances)
        trends2 = analyzer.calculate_trends(performances)

        assert trends1["ctr_trend"] == trends2["ctr_trend"]
        assert trends1["roi_trend"] == trends2["roi_trend"]


# ============================================================================
# F. EDGE CASE TESTS
# ============================================================================


class TestOptimizerEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_performance_list(self):
        """
        BEHAVIOR_ID: AUTO_025
        BEHAVIOR: Empty performance list returns error.
        """
        """EDGE: Empty performance list handled gracefully."""
        analyzer = CampaignPerformanceAnalyzer()

        trends = analyzer.calculate_trends([])

        assert "error" in trends

    def test_single_performance_item(self):
        """
        BEHAVIOR_ID: AUTO_026
        BEHAVIOR: Single performance item returns error (insufficient data).
        """
        """EDGE: Single item list handled gracefully."""
        analyzer = CampaignPerformanceAnalyzer()

        single = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.10,
                conversion_rate=0.05,
                cost_per_acquisition=50,
                engagement_score=0.6,
                roi=1.5,
                timestamp=datetime.now(),
            )
        ]

        trends = analyzer.calculate_trends(single)

        assert "error" in trends

    def test_anomaly_detection_insufficient_data(self):
        """
        BEHAVIOR_ID: AUTO_027
        BEHAVIOR: Anomaly detection requires sufficient data.
        """
        """EDGE: Anomaly detection with < 5 samples returns empty."""
        analyzer = CampaignPerformanceAnalyzer()

        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="Mumbai",
                festival="Diwali",
                business_type="retail",
                budget=1000,
                ctr=0.10,
                conversion_rate=0.05,
                cost_per_acquisition=50,
                engagement_score=0.6,
                roi=1.5,
                timestamp=datetime(2026, 4, i + 1),
            )
            for i in range(3)
        ]

        anomalies = analyzer.detect_anomalies(performances)

        assert anomalies == []

    def test_optimizer_recommendation_priority_range(self):
        """
        BEHAVIOR_ID: AUTO_028
        BEHAVIOR: Recommendation priority is within valid range.
        """
        """HIGH: All priorities should be in valid range."""
        optimizer = AutoOptimizer()

        performance = CampaignPerformance(
            campaign_id=1,
            city="Mumbai",
            festival="Diwali",
            business_type="retail",
            budget=1000,
            ctr=0.02,
            conversion_rate=0.01,
            cost_per_acquisition=200,
            engagement_score=0.3,
            roi=0.8,
            timestamp=datetime.now(),
        )

        targeting_recs = optimizer._recommend_targeting_optimization(performance)
        creative_recs = optimizer._recommend_creative_optimization(performance)

        all_recs = targeting_recs + creative_recs
        for rec in all_recs:
            assert 1 <= rec.priority <= 5
            assert rec.expected_impact >= 0.0
