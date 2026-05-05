"""
Domain analytics test fixtures - competitive intelligence mocking.
"""

from datetime import datetime
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def mock_competitor_price_point():
    """Provide a mock competitor price point."""
    return MagicMock(
        competitor="TestCompetitor",
        service="campaign_generation",
        price=150.0,
        currency="USD",
        unit="per_campaign",
        timestamp=datetime.now(),
        source_url="https://test.com",
    )


@pytest.fixture
def mock_competitive_monitor():
    """Provide a mock competitive monitor with test data."""
    from apps.backend.infrastructure.analytics.competitive import (
        CompetitiveIntelligenceConfig,
        CompetitiveMonitor,
    )

    config = CompetitiveIntelligenceConfig(test_mode=True)
    monitor = CompetitiveMonitor(config=config)
    return monitor


@pytest.fixture
def mock_dynamic_pricing_engine(mock_competitive_monitor):
    """Provide a mock dynamic pricing engine."""
    from apps.backend.infrastructure.analytics.competitive import DynamicPricingEngine

    return DynamicPricingEngine(mock_competitive_monitor)
