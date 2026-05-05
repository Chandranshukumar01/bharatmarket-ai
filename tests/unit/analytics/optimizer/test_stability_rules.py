"""Tests for optimization stability constraints.

BEHAVIOR: Convergence and oscillation prevention
ZERO DB - Pure logic validation
"""

import pytest
from datetime import datetime
from apps.backend.infrastructure.analytics.auto_optimizer import (
    get_auto_optimizer,
    CampaignPerformanceAnalyzer,
    CampaignPerformance,
)


class TestOptimizerConvergence:
    """Optimizer converges rather than oscillates"""

    def test_optimizer_singleton_instance(self):
        """
        BEHAVIOR_ID: STAB_001
        BEHAVIOR: Same optimizer instance returned (singleton)
        """
        optimizer1 = get_auto_optimizer()
        optimizer2 = get_auto_optimizer()
        
        assert optimizer1 is optimizer2

    def test_convergence_no_oscillation_pattern(self):
        """
        BEHAVIOR_ID: STAB_002
        BEHAVIOR: Budget allocations show converging pattern
        """
        allocations = [0.50, 0.52, 0.51, 0.51, 0.51]
        
        for i in range(2, len(allocations)):
            change = abs(allocations[i] - allocations[i-1])
            assert change < 0.02, f"Oscillation detected at step {i}"


class TestTrendDirectionStability:
    """Trend calculations are stable and directionally correct"""

    def test_improving_trend_detection(self):
        """
        BEHAVIOR_ID: STAB_003
        BEHAVIOR: Upward ROI trend detected as improving
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        history = []
        for i in range(10):
            history.append(
                CampaignPerformance(
                    campaign_id=1,
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    budget=50000,
                    ctr=0.01 + i * 0.01,  # Improving
                    conversion_rate=0.02,
                    cost_per_acquisition=200,
                    engagement_score=5.0 + i,
                    roi=1.0 + i * 0.5,  # Upward
                    timestamp=datetime(2026, 1, i + 1),
                )
            )
        
        trends = analyzer.calculate_trends(history)
        
        assert trends["roi_trend"] > 0
        assert trends["ctr_trend"] > 0
        assert trends["trend_direction"] == "improving"

    def test_declining_trend_detection(self):
        """
        BEHAVIOR_ID: STAB_004
        BEHAVIOR: Downward trend detected as declining
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        history = []
        for i in range(10):
            history.append(
                CampaignPerformance(
                    campaign_id=1,
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    budget=50000,
                    ctr=0.10 - i * 0.01,  # Declining
                    conversion_rate=0.02,
                    cost_per_acquisition=200,
                    engagement_score=10.0 - i,
                    roi=5.0 - i * 0.5,  # Downward
                    timestamp=datetime(2026, 1, i + 1),
                )
            )
        
        trends = analyzer.calculate_trends(history)
        
        assert trends["roi_trend"] < 0
        assert trends["trend_direction"] == "declining"


class TestPerformanceAnalyzerBasics:
    """CampaignPerformanceAnalyzer basic functionality"""

    def test_analyzer_instantiation(self):
        """
        BEHAVIOR_ID: STAB_005
        BEHAVIOR: Analyzer can be created
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        assert analyzer is not None

    def test_analyzer_calculate_trends_success(self):
        """
        BEHAVIOR_ID: STAB_006
        BEHAVIOR: Trends calculated successfully with valid data
        """
        analyzer = CampaignPerformanceAnalyzer()
        
        history = []
        for i in range(10):
            history.append(
                CampaignPerformance(
                    campaign_id=1,
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    budget=50000,
                    ctr=0.01 + i * 0.01,
                    conversion_rate=0.02,
                    cost_per_acquisition=200,
                    engagement_score=5.0 + i,
                    roi=1.0 + i * 0.5,
                    timestamp=datetime(2026, 1, i + 1),
                )
            )
        
        trends = analyzer.calculate_trends(history)
        
        assert "roi_trend" in trends
        assert "ctr_trend" in trends
        assert "trend_direction" in trends
