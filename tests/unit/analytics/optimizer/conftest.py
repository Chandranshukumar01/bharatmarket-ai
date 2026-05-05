"""Shared fixtures for optimizer unit tests.

NO DB ACCESS - All fixtures use mocks or pure logic.
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock


@pytest.fixture
def sample_campaign_performance():
    """Create a sample CampaignPerformance instance."""
    from apps.backend.infrastructure.analytics.auto_optimizer import CampaignPerformance
    
    return CampaignPerformance(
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


@pytest.fixture
def optimizer_instance():
    """Get auto-optimizer singleton instance."""
    from apps.backend.infrastructure.analytics.auto_optimizer import get_auto_optimizer
    return get_auto_optimizer()


@pytest.fixture
def mock_performance_history():
    """Create mock performance history for trend analysis."""
    from apps.backend.infrastructure.analytics.auto_optimizer import CampaignPerformance
    from datetime import datetime
    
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
    return history
