"""Tests for competitive_intelligence.py (backend/domain/analytics/competitive_intelligence.py).

Competitive Intelligence & Dynamic Pricing Engine tests.
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.analytics.competitive_intelligence import (
    CompetitiveIntelligenceConfig,
    CompetitorProfile,
    PricingRecommendation,
    get_competitive_monitor,
    get_pricing_engine,
)


@pytest.mark.unit
def test_competitive_intelligence_config_default():
    """Test CompetitiveIntelligenceConfig with defaults."""
    config = CompetitiveIntelligenceConfig()
    
    assert len(config.default_competitors) > 0
    assert config.http_timeout == 10.0
    assert config.max_response_bytes == 2 * 1024 * 1024


@pytest.mark.unit
def test_competitive_intelligence_config_custom():
    """Test CompetitiveIntelligenceConfig with custom values."""
    custom_competitors = [{"name": "TestCompetitor", "threat_level": "HIGH"}]
    config = CompetitiveIntelligenceConfig(
        default_competitors=custom_competitors,
        http_timeout=5.0
    )
    
    assert config.default_competitors == custom_competitors
    assert config.http_timeout == 5.0


@pytest.mark.unit
def test_competitor_profile_creation():
    """Test CompetitorProfile creation."""
    profile = CompetitorProfile(
        name="TestCompetitor",
        url="https://test.com",
        services=["analytics"],
        threat_level="MEDIUM",
        last_updated=datetime.now()
    )
    
    assert profile.name == "TestCompetitor"
    assert profile.threat_level == "MEDIUM"


@pytest.mark.unit
def test_pricing_recommendation_creation():
    """Test PricingRecommendation creation."""
    recommendation = PricingRecommendation(
        service="prediction",
        current_price=500.0,
        recommended_price=600.0,
        reasoning="Market rate increase",
        confidence=0.8,
        urgency="medium"
    )
    
    assert recommendation.service == "prediction"
    assert recommendation.recommended_price == 600.0
    assert recommendation.confidence == 0.8


@pytest.mark.unit
def test_get_competitive_monitor_singleton():
    """Test get_competitive_monitor returns singleton."""
    monitor1 = get_competitive_monitor()
    monitor2 = get_competitive_monitor()
    
    assert monitor1 is monitor2


@pytest.mark.unit
def test_get_pricing_engine_singleton():
    """Test get_pricing_engine returns singleton."""
    engine1 = get_pricing_engine()
    engine2 = get_pricing_engine()
    
    assert engine1 is engine2


@pytest.mark.unit
@pytest.mark.asyncio
async def test_competitive_monitor_get_competitors():
    """Test getting competitor list."""
    monitor = get_competitive_monitor()
    
    competitors = await monitor.get_competitors()
    
    assert isinstance(competitors, list)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_competitive_monitor_get_competitive_positioning():
    """Test getting competitive positioning."""
    monitor = get_competitive_monitor()
    
    positioning = await monitor.get_competitive_positioning()
    
    assert isinstance(positioning, dict)
    assert "position" in positioning or "advantages" in positioning


@pytest.mark.unit
def test_pricing_engine_calculate_price():
    """Test pricing engine calculation."""
    engine = get_pricing_engine()
    
    price = engine.calculate_price(
        service="prediction",
        base_cost=100.0,
        competitor_prices=[150.0, 200.0, 180.0]
    )
    
    assert isinstance(price, float)
    assert price > 0


@pytest.mark.unit
def test_pricing_engine_get_market_rate():
    """Test getting market rate for service."""
    engine = get_pricing_engine()
    
    market_rate = engine.get_market_rate("prediction")
    
    assert isinstance(market_rate, float)
    assert market_rate >= 0
