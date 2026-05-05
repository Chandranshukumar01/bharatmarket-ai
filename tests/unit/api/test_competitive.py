"""Tests for competitive.py (backend/api/competitive.py).

Competitive Intelligence API endpoints tests.
"""

import pytest
from unittest.mock import MagicMock, patch

from apps.backend.api.competitive import (
    CompetitorResponse,
    PricingComparison,
    get_competitive_positioning,
    list_competitors,
)


@pytest.mark.unit
def test_competitor_response_model():
    """Test CompetitorResponse model."""
    competitor = CompetitorResponse(
        name="Competitor A",
        threat_level="HIGH",
        services=["analytics", "prediction"],
        weaknesses=["slow", "expensive"],
        our_advantage="Better accuracy",
        monitoring_active=True,
    )

    assert competitor.name == "Competitor A"
    assert competitor.threat_level == "HIGH"


@pytest.mark.unit
def test_pricing_comparison_model():
    """Test PricingComparison model."""
    comparison = PricingComparison(
        service="prediction",
        our_price=500.0,
        competitor_avg=66000.0,
        our_position="competitive",
        recommendation="Maintain pricing",
    )

    assert comparison.our_price == 500.0
    assert comparison.our_position == "competitive"


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.competitive.get_competitive_monitor")
async def test_get_competitive_positioning(mock_get_monitor):
    """Test competitive positioning endpoint."""
    mock_monitor = MagicMock()
    mock_monitor.get_competitive_positioning.return_value = {
        "position": "leader",
        "advantages": ["price", "accuracy"],
    }
    mock_get_monitor.return_value = mock_monitor

    result = await get_competitive_positioning()

    assert result["position"] == "leader"
    mock_monitor.get_competitive_positioning.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.competitive.get_competitive_monitor")
@pytest.mark.parametrize(
    "threat_level,expected_len",
    [(None, 2), ("HIGH", 1)],
    ids=["no_filter", "high_threat_filter"]
)
async def test_list_competitors(mock_get_monitor, threat_level, expected_len):
    """Test list competitors endpoint with and without filters."""
    mock_monitor = MagicMock()
    mock_monitor.competitors = [
        {"name": "Competitor A", "threat_level": "HIGH", "active": True},
        {"name": "Competitor B", "threat_level": "MEDIUM", "active": True},
    ]
    mock_get_monitor.return_value = mock_monitor

    result = await list_competitors(threat_level=threat_level, active_only=True)

    assert len(result) == expected_len
    
    if threat_level:
        assert all(c.threat_level == threat_level for c in result)
