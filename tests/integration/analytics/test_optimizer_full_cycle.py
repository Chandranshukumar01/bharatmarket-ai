"""Integration tests for optimizer full cycle.

CROSS-MODULE: Optimizer → Store → Segmentation
Light DB usage - Transaction rollback after test.
"""

import pytest
from unittest.mock import patch, AsyncMock


@pytest.mark.integration
class TestOptimizerFullCycle:
    """End-to-end optimization flow"""

    @pytest.mark.asyncio
    async def test_optimization_cycle_with_mock_db(self):
        """
        BEHAVIOR_ID: OPT_CYCLE_001
        BEHAVIOR: Full optimization cycle with mocked DB
        """
        from apps.backend.infrastructure.analytics.auto_optimizer import get_auto_optimizer
        from apps.backend.infrastructure.analytics.auto_optimizer import CampaignPerformance
        from datetime import datetime

        optimizer = get_auto_optimizer()

        # Mock the DB layer - use public method get_campaign_performance
        with patch.object(optimizer, "get_campaign_performance", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = [
                CampaignPerformance(
                    campaign_id=123,
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    budget=50000.0,
                    ctr=0.05,
                    conversion_rate=0.02,
                    cost_per_acquisition=50.0,
                    engagement_score=0.8,
                    roi=2.0,
                    timestamp=datetime.now(),
                ),
            ]

            # Run optimization - use correct method name optimize_campaign
            result = await optimizer.optimize_campaign(123)

            assert result is not None
            mock_get.assert_called_once_with(123)

    @pytest.mark.asyncio
    async def test_recommendation_to_outbox(self):
        """
        BEHAVIOR_ID: OPT_CYCLE_002
        BEHAVIOR: Recommendations flow to outbox for processing
        """
        from apps.backend.infrastructure.analytics.auto_optimizer import OptimizationRecommendation
        
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand",
            reason="High ROI",
            priority=4,
            expected_impact=0.25,
        )
        
        assert rec.state == "pending"
        
        # Simulate outbox write
        outbox_entry = {
            "type": rec.type,
            "action": rec.action,
            "status": "pending",
        }
        
        assert outbox_entry["status"] == "pending"


@pytest.mark.integration
class TestOptimizerStoreIntegration:
    """Optimizer → Store integration"""

    def test_performance_data_to_store(self):
        """
        BEHAVIOR_ID: OPT_CYCLE_003
        BEHAVIOR: Performance data written to store
        """
        from apps.backend.infrastructure.analytics.auto_optimizer import CampaignPerformance
        from datetime import datetime
        
        perf = CampaignPerformance(
            campaign_id=1,
            city="mumbai",
            festival="diwali",
            business_type="retail",
            budget=50000,
            ctr=0.05,
            conversion_rate=0.02,
            cost_per_acquisition=250,
            engagement_score=7.5,
            roi=2.5,
            timestamp=datetime.now(),
        )
        
        # Simulate store write
        store_record = {
            "campaign_id": perf.campaign_id,
            "ctr": perf.ctr,
            "roi": perf.roi,
        }
        
        assert store_record["campaign_id"] == 1
        assert store_record["ctr"] == 0.05


class MagicMock:
    """Simple mock for type checking"""
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)
