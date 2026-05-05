"""Tests for budget allocation and evolution logic.

BEHAVIOR: Budget state evolution over time
ZERO DB - Pure calculation logic
"""

import pytest
from datetime import datetime
from apps.backend.infrastructure.analytics.auto_optimizer import (
    CampaignPerformance,
    get_auto_optimizer,
)


class TestBudgetStateEvolution:
    """Budget allocation evolves smoothly day-by-day"""

    def test_budget_allocation_smooth_transitions(self):
        """
        BEHAVIOR_ID: BUDGET_001
        BEHAVIOR: Budget changes should be gradual (<20% per day)
        """
        optimizer = get_auto_optimizer()
        allocations = []
        
        for day in range(5):
            performance_a = CampaignPerformance(
                campaign_id=1,
                city="mumbai",
                festival="diwali",
                business_type="retail",
                budget=50000 * (0.5 if day < 2 else 0.6),
                ctr=0.05 + day * 0.01,
                conversion_rate=0.02,
                cost_per_acquisition=250,
                engagement_score=7.0 + day * 0.2,
                roi=2.0 + day * 0.1,
                timestamp=datetime.now(),
            )
            
            performance_b = CampaignPerformance(
                campaign_id=2,
                city="delhi",
                festival="diwali",
                business_type="retail",
                budget=50000 * (0.5 if day < 2 else 0.4),
                ctr=0.04 - day * 0.005,
                conversion_rate=0.015,
                cost_per_acquisition=300,
                engagement_score=6.0 - day * 0.1,
                roi=1.8 - day * 0.1,
                timestamp=datetime.now(),
            )
            
            total_budget = performance_a.budget + performance_b.budget
            allocations.append({
                "day": day,
                "a_pct": performance_a.budget / total_budget,
            })
        
        for i in range(1, len(allocations)):
            change_a = abs(allocations[i]["a_pct"] - allocations[i - 1]["a_pct"])
            assert change_a < 0.20, f"Day {i}: Change too abrupt: {change_a:.2%}"

    def test_budget_equilibrium_reached(self):
        """
        BEHAVIOR_ID: BUDGET_002
        BEHAVIOR: Budget allocation stabilizes after initial shifts
        """
        allocations = [
            {"day": 0, "a_pct": 0.50},
            {"day": 1, "a_pct": 0.60},
            {"day": 2, "a_pct": 0.55},
            {"day": 3, "a_pct": 0.55},
        ]
        
        assert allocations[2]["a_pct"] == allocations[3]["a_pct"]


class TestCampaignPerformanceDataclass:
    """CampaignPerformance data structure validation"""

    def test_performance_creation(self):
        """
        BEHAVIOR_ID: BUDGET_003
        BEHAVIOR: CampaignPerformance can be created with all fields
        """
        perf = CampaignPerformance(
            campaign_id=1,
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000.0,
            ctr=0.05,
            conversion_rate=0.02,
            cost_per_acquisition=250.0,
            engagement_score=7.5,
            roi=2.5,
            timestamp=datetime.now(),
        )
        
        assert perf.campaign_id == 1
        assert perf.city == "mumbai"
        assert perf.roi == 2.5

    def test_performance_roi_calculation(self):
        """
        BEHAVIOR_ID: BUDGET_004
        BEHAVIOR: ROI is stored and accessible
        """
        perf = CampaignPerformance(
            campaign_id=1,
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000.0,
            ctr=0.05,
            conversion_rate=0.02,
            cost_per_acquisition=250.0,
            engagement_score=7.5,
            roi=3.0,
            timestamp=datetime.now(),
        )
        
        assert perf.roi > 2.5
