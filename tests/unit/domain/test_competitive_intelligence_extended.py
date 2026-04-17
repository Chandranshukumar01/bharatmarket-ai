"""Tests for competitive_intelligence.py (backend/domain/analytics/competitive_intelligence.py).

Competitive Intelligence & Dynamic Pricing Engine comprehensive tests.
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.analytics.competitive_intelligence import (
    CompetitiveIntelligenceConfig,
    CompetitorPricePoint,
    MarketTrend,
    HttpClientProtocol,
    CompetitiveMonitor,
    get_competitive_monitor,
)


@pytest.mark.unit
def test_competitive_intelligence_config_defaults():
    """Test CompetitiveIntelligenceConfig default values."""
    config = CompetitiveIntelligenceConfig()
    
    assert len(config.default_competitors) > 0
    assert config.http_timeout == 10.0
    assert config.max_response_bytes == 2 * 1024 * 1024
    assert config.scan_interval_seconds == 86400
    assert config.price_history_days == 30
    assert config.test_mode is False


@pytest.mark.unit
def test_competitive_intelligence_config_custom():
    """Test CompetitiveIntelligenceConfig with custom values."""
    config = CompetitiveIntelligenceConfig(
        http_timeout=5.0,
        test_mode=True,
        scan_interval_seconds=3600
    )
    
    assert config.http_timeout == 5.0
    assert config.test_mode is True
    assert config.scan_interval_seconds == 3600


@pytest.mark.unit
def test_competitor_price_point_creation():
    """Test CompetitorPricePoint dataclass."""
    price_point = CompetitorPricePoint(
        competitor="TestCompetitor",
        service="campaign_generation",
        price=500.0,
        currency="INR",
        unit="per_campaign",
        timestamp=datetime.now(),
        source_url="https://example.com/scrape"
    )
    
    assert price_point.competitor == "TestCompetitor"
    assert price_point.service == "campaign_generation"
    assert price_point.price == 500.0


@pytest.mark.unit
def test_market_trend_creation():
    """Test MarketTrend dataclass."""
    trend = MarketTrend(
        trend_type="price_change",
        description="Prices increased by 10%",
        competitor="CompetitorA",
        detected_at=datetime.now()
    )
    
    assert trend.trend_type == "price_change"
    assert trend.competitor == "CompetitorA"


@pytest.mark.unit
def test_competitive_monitor_init():
    """Test CompetitiveMonitor initialization."""
    monitor = CompetitiveMonitor()
    
    assert hasattr(monitor, 'competitors')
    assert hasattr(monitor, 'price_history')
    assert hasattr(monitor, 'config')


@pytest.mark.unit
def test_competitive_monitor_with_config():
    """Test CompetitiveMonitor with custom config."""
    config = CompetitiveIntelligenceConfig(test_mode=True)
    monitor = CompetitiveMonitor(config=config)
    
    assert monitor.config.test_mode is True


@pytest.mark.unit
def test_competitive_monitor_singleton():
    """Test get_competitive_monitor returns singleton."""
    monitor1 = get_competitive_monitor()
    monitor2 = get_competitive_monitor()
    
    assert monitor1 is monitor2


@pytest.mark.unit
def test_validate_and_extract_domain():
    """Test URL domain extraction."""
    monitor = CompetitiveMonitor()
    
    domain = monitor._validate_and_extract_domain("https://example.com/pricing")
    assert domain == "example.com"


@pytest.mark.unit
def test_validate_and_extract_domain_invalid():
    """Test URL validation with invalid URL."""
    monitor = CompetitiveMonitor()
    
    with pytest.raises(ValueError):
        monitor._validate_and_extract_domain("not-a-valid-url")


@pytest.mark.unit
def test_add_competitor():
    """Test adding competitor."""
    monitor = CompetitiveMonitor()
    
    result = monitor.add_competitor(
        name="TestCompetitor",
        url="https://test.com/pricing",
        services=["crm"]
    )
    
    assert result is True
    assert len(monitor.competitors) > 0


@pytest.mark.unit
def test_add_competitor_duplicate():
    """Test adding duplicate competitor."""
    monitor = CompetitiveMonitor()
    
    monitor.add_competitor(
        name="TestCompetitor",
        url="https://test.com/pricing"
    )
    
    # Try adding again
    result = monitor.add_competitor(
        name="TestCompetitor2",
        url="https://test.com/pricing"  # Same domain
    )
    
    # Should handle duplicate gracefully
    assert isinstance(result, bool)


@pytest.mark.unit
def test_get_monitored_domains():
    """Test getting monitored domains."""
    monitor = CompetitiveMonitor()
    
    monitor.add_competitor(
        name="TestComp",
        url="https://test.com/pricing"
    )
    
    domains = monitor.get_monitored_domains()
    
    assert isinstance(domains, set)
    assert "test.com" in domains


@pytest.mark.unit
def test_remove_competitor():
    """Test removing competitor."""
    monitor = CompetitiveMonitor()
    
    monitor.add_competitor(
        name="ToRemove",
        url="https://remove.com/pricing"
    )
    
    result = monitor.remove_competitor("ToRemove")
    
    assert result is True


@pytest.mark.unit
def test_remove_competitor_not_found():
    """Test removing non-existent competitor."""
    monitor = CompetitiveMonitor()
    
    result = monitor.remove_competitor("NonExistent")
    
    assert result is False


@pytest.mark.unit
def test_detect_currency_inr():
    """Test currency detection for INR."""
    monitor = CompetitiveMonitor()
    
    currency = monitor._detect_currency("₹500 per month")
    assert currency == "INR"


@pytest.mark.unit
def test_detect_currency_usd():
    """Test currency detection for USD."""
    monitor = CompetitiveMonitor()
    
    currency = monitor._detect_currency("$500 per month")
    assert currency == "USD"


@pytest.mark.unit
def test_detect_currency_default():
    """Test currency detection defaults to INR."""
    monitor = CompetitiveMonitor()
    
    currency = monitor._detect_currency("500 per month")
    assert currency == "INR"


@pytest.mark.unit
def test_detect_unit_monthly():
    """Test unit detection for monthly pricing."""
    monitor = CompetitiveMonitor()
    
    unit = monitor._detect_unit("$500/month")
    assert unit == "per_month"


@pytest.mark.unit
def test_detect_unit_annual():
    """Test unit detection for annual pricing."""
    monitor = CompetitiveMonitor()
    
    unit = monitor._detect_unit("$5000/year")
    assert unit == "per_year"


@pytest.mark.unit
def test_detect_unit_request():
    """Test unit detection for per-request pricing."""
    monitor = CompetitiveMonitor()
    
    unit = monitor._detect_unit("$0.01 per request")
    assert unit == "per_request"
