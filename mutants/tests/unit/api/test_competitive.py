"""Tests for competitive.py (backend/api/competitive.py).

Competitive Intelligence API endpoints tests.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from backend.api.competitive import (
    router,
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
        monitoring_active=True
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
        recommendation="Maintain pricing"
    )
    
    assert comparison.our_price == 500.0
    assert comparison.our_position == "competitive"


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.competitive.get_competitive_monitor')
async def test_get_competitive_positioning(mock_get_monitor):
    """Test competitive positioning endpoint."""
    mock_monitor = MagicMock()
    mock_monitor.get_competitive_positioning.return_value = {
        "position": "leader",
        "advantages": ["price", "accuracy"]
    }
    mock_get_monitor.return_value = mock_monitor
    
    result = await get_competitive_positioning()
    
    assert result["position"] == "leader"
    mock_monitor.get_competitive_positioning.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.competitive.get_competitive_monitor')
async def test_list_competitors(mock_get_monitor):
    """Test list competitors endpoint."""
    mock_monitor = MagicMock()
    mock_monitor.competitors = [
        {"name": "Competitor A", "threat_level": "HIGH", "active": True},
        {"name": "Competitor B", "threat_level": "MEDIUM", "active": True}
    ]
    mock_get_monitor.return_value = mock_monitor
    
    result = await list_competitors(threat_level=None, active_only=True)
    
    assert len(result) == 2
    assert result[0].name == "Competitor A"


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.competitive.get_competitive_monitor')
async def test_list_competitors_with_filter(mock_get_monitor):
    """Test list competitors with threat level filter."""
    mock_monitor = MagicMock()
    mock_monitor.competitors = [
        {"name": "Competitor A", "threat_level": "HIGH", "active": True},
        {"name": "Competitor B", "threat_level": "MEDIUM", "active": True}
    ]
    mock_get_monitor.return_value = mock_monitor
    
    result = await list_competitors(threat_level="HIGH", active_only=True)
    
    assert len(result) == 1
    assert result[0].threat_level == "HIGH"
