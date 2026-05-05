"""Risk-based comprehensive tests for Competitive Monitor.

Risk Score: 0.50 (Market awareness + dynamic pricing engine)
Focus: SSRF protection, price extraction, monitoring loop, competitor management
"""

import pytest
import asyncio
from datetime import datetime, timedelta, UTC
from unittest.mock import patch, AsyncMock, MagicMock, Mock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.infrastructure.analytics.competitive import (
    CompetitiveIntelligenceConfig,
    CompetitorPricePoint,
    MarketTrend,
    CompetitiveMonitor,
)


# ============================================================================
# A. CONFIGURATION (CRITICAL)
# ============================================================================

class TestConfiguration:
    """CRITICAL: Config must have defaults and security settings."""

    def test_default_competitors_loaded(self):
        """
        BEHAVIOR_ID: COMP_001
        BEHAVIOR: Config must have default competitors defined.
        """
        config = CompetitiveIntelligenceConfig()
        
        assert len(config.default_competitors) >= 2
        assert any(c["name"] == "HubSpotIndia" for c in config.default_competitors)
        assert any(c["name"] == "Jasper" for c in config.default_competitors)

    def test_ssrf_protection_settings(self):
        """
        BEHAVIOR_ID: COMP_002
        BEHAVIOR: Must have SSRF protection settings.
        """
        config = CompetitiveIntelligenceConfig()
        
        assert config.http_timeout == 10.0
        assert config.max_response_bytes == 2 * 1024 * 1024  # 2MB limit

    def test_user_agent_set(self):
        """
        BEHAVIOR_ID: COMP_003
        BEHAVIOR: Must identify itself with User-Agent.
        """
        config = CompetitiveIntelligenceConfig()
        
        assert "BharatMarket" in config.user_agent
        assert "Research" in config.user_agent

    def test_scan_interval_sensible(self):
        """
        BEHAVIOR_ID: COMP_004
        BEHAVIOR: Must have sensible scan interval (24 hours).
        """
        config = CompetitiveIntelligenceConfig()
        
        assert config.scan_interval_seconds == 86400

    def test_price_history_retention(self):
        """
        BEHAVIOR_ID: COMP_005
        BEHAVIOR: Must retain price history for analysis.
        """
        config = CompetitiveIntelligenceConfig()
        
        assert config.price_history_days == 30

    def test_competitive_test_mode_flag(self):
        """
        BEHAVIOR_ID: COMP_006
        BEHAVIOR: Must support test mode for safe testing.
        """
        config = CompetitiveIntelligenceConfig(test_mode=True)
        
        assert config.test_mode is True


# ============================================================================
# B. COMPETITOR MANAGEMENT (CRITICAL)
# ============================================================================

class TestCompetitorManagement:
    """CRITICAL: Must manage competitor list with deduplication."""

    def test_loads_default_competitors_on_init(self):
        """
        BEHAVIOR_ID: COMP_007
        BEHAVIOR: Must load competitors from config on init.
        """
        monitor = CompetitiveMonitor()
        
        assert len(monitor.competitors) >= 2
        assert len(monitor._monitored_domains) > 0

    def test_adds_competitor_with_validation(self):
        """
        BEHAVIOR_ID: COMP_008
        BEHAVIOR: Must validate URL and extract domain.
        """
        monitor = CompetitiveMonitor()
        
        result = monitor.add_competitor(
            name="TestCompetitor",
            url="https://test.com/pricing",
            services=["analytics"],
        )
        
        assert result is True
        assert "test.com" in monitor._monitored_domains
        assert any(c["name"] == "TestCompetitor" for c in monitor.competitors)

    def test_rejects_duplicate_domain(self):
        """
        BEHAVIOR_ID: COMP_009
        BEHAVIOR: Must reject duplicate competitor domains.
        """
        monitor = CompetitiveMonitor()
        
        # Add first
        monitor.add_competitor(name="Test1", url="https://example.com")
        
        # Try duplicate
        result = monitor.add_competitor(name="Test2", url="https://example.com/pricing")
        
        assert result is False

    def test_validates_url_format(self):
        """
        BEHAVIOR_ID: COMP_010
        BEHAVIOR: Must reject invalid URLs.
        """
        monitor = CompetitiveMonitor()

        with pytest.raises(ValueError):
            monitor.add_competitor(name="Invalid", url="not-a-url")

    def test_removes_competitor(self):
        """
        BEHAVIOR_ID: COMP_011
        BEHAVIOR: Must remove competitor and clean up domain set.
        """
        monitor = CompetitiveMonitor()
        
        monitor.add_competitor(name="ToRemove", url="https://remove.com")
        assert "remove.com" in monitor._monitored_domains
        
        result = monitor.remove_competitor("ToRemove")
        
        assert result is True
        assert "remove.com" not in monitor._monitored_domains

    def test_gets_monitored_domains(self):
        """
        BEHAVIOR_ID: COMP_012
        BEHAVIOR: Must return copy of monitored domains.
        """
        monitor = CompetitiveMonitor()
        
        domains = monitor.get_monitored_domains()
        
        assert isinstance(domains, set)
        # Should be a copy, not the original
        domains.add("new.com")
        assert "new.com" not in monitor._monitored_domains


# ============================================================================
# C. SSRF PROTECTION (CRITICAL)
# ============================================================================

class TestSSRFProtection:
    """CRITICAL: Must prevent SSRF attacks during scraping."""

    @pytest.mark.asyncio
    async def test_blocks_private_ips(self):
        """
        BEHAVIOR_ID: COMP_013
        BEHAVIOR: Must block private IP addresses.
        """
        monitor = CompetitiveMonitor()
        
        mock_competitor = {
            "name": "Test",
            "url": "http://192.168.1.1/admin",  # Private IP
        }
        
        result = await monitor._scrape_competitor(mock_competitor)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_blocks_loopback_ips(self):
        """
        BEHAVIOR_ID: COMP_014
        BEHAVIOR: Must block loopback addresses.
        """
        monitor = CompetitiveMonitor()
        
        mock_competitor = {
            "name": "Test",
            "url": "http://127.0.0.1:8080/secret",
        }
        
        result = await monitor._scrape_competitor(mock_competitor)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_validates_url_scheme(self):
        """CRITICAL: Must validate URL scheme (http/https only)."""
        monitor = CompetitiveMonitor()
        
        mock_competitor = {
            "name": "Test",
            "url": "file:///etc/passwd",  # Invalid scheme
        }
        
        result = await monitor._scrape_competitor(mock_competitor)
        
        assert "error" in result

    @pytest.mark.asyncio
    async def test_enforces_response_size_limit(self):
        """CRITICAL: Must limit response size."""
        monitor = CompetitiveMonitor()
        monitor.config.max_response_bytes = 1000
        
        # Mock client that returns large content
        mock_client = AsyncMock()
        mock_response = AsyncMock()
        mock_response.headers = {"Content-Length": "5000000"}  # 5MB
        mock_response.aiter_text = AsyncMock(return_value=[])
        mock_client.stream.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_client.stream.return_value.__aexit__ = AsyncMock(return_value=False)
        
        monitor._http_client = mock_client
        
        mock_competitor = {"name": "Test", "url": "https://example.com"}
        
        result = await monitor._scrape_competitor(mock_competitor)
        
        assert "error" in result or "Payload too large" in str(result)


# ============================================================================
# D. PRICE EXTRACTION
# ============================================================================

class TestPriceExtraction:
    """HIGH: Must extract and parse pricing information."""

    def test_parses_inr_prices(self):
        """CRITICAL: Must parse INR prices (₹500, Rs. 1000)."""
        monitor = CompetitiveMonitor()
        
        result = monitor._parse_price_text("₹500 per month")
        
        assert result is not None
        assert result["amount"] == 500.0

    def test_parses_usd_prices(self):
        """CRITICAL: Must parse USD prices ($10, USD 20)."""
        monitor = CompetitiveMonitor()
        
        result = monitor._parse_price_text("$10.99 per user")
        
        assert result is not None
        assert result["amount"] == 10.99

    def test_handles_comma_separators(self):
        """HIGH: Must handle Indian number format (₹1,00,000)."""
        monitor = CompetitiveMonitor()
        
        result = monitor._parse_price_text("₹1,00,000 annually")
        
        assert result is not None
        assert result["amount"] == 100000.0

    def test_returns_none_for_invalid_text(self):
        """HIGH: Must return None for non-price text."""
        monitor = CompetitiveMonitor()
        
        result = monitor._parse_price_text("Contact us for pricing")
        
        assert result is None


# ============================================================================
# E. MONITORING LIFECYCLE
# ============================================================================

class TestMonitoringLifecycle:
    """HIGH: Must start/stop monitoring loop correctly."""

    @pytest.mark.asyncio
    async def test_starts_monitoring(self):
        """HIGH: Must start monitoring loop."""
        monitor = CompetitiveMonitor(config=CompetitiveIntelligenceConfig(test_mode=True))
        
        with patch.object(monitor, "_monitoring_loop", new_callable=AsyncMock):
            await monitor.start()
            
            assert monitor.running is True
            assert monitor._task is not None

    @pytest.mark.asyncio
    async def test_stops_monitoring(self):
        """HIGH: Must stop monitoring loop gracefully."""
        monitor = CompetitiveMonitor(config=CompetitiveIntelligenceConfig(test_mode=True))
        
        with patch.object(monitor, "_monitoring_loop", new_callable=AsyncMock) as mock_loop:
            mock_loop.side_effect = asyncio.CancelledError()
            await monitor.start()
            await monitor.stop()
            
            assert monitor.running is False

    @pytest.mark.asyncio
    async def test_no_duplicate_start(self):
        """HIGH: Must not start multiple monitoring loops."""
        monitor = CompetitiveMonitor(config=CompetitiveIntelligenceConfig(test_mode=True))
        
        with patch.object(monitor, "_monitoring_loop", new_callable=AsyncMock):
            await monitor.start()
            original_task = monitor._task
            await monitor.start()  # Try to start again
            
            assert monitor._task is original_task


# ============================================================================
# F. PRICE POINT RECORDING
# ============================================================================

class TestPricePointRecording:
    """HIGH: Must record price observations."""

    def test_creates_price_point(self):
        """CRITICAL: Must create price point with all fields."""
        point = CompetitorPricePoint(
            competitor="HubSpotIndia",
            service="crm",
            price=66000.0,
            currency="INR",
            unit="per_month",
            timestamp=datetime.now(),
            source_url="https://hubspot.com/pricing",
        )
        
        assert point.competitor == "HubSpotIndia"
        assert point.price == 66000.0
        assert point.currency == "INR"

    def test_stores_price_history(self):
        """HIGH: Must store price history by competitor."""
        monitor = CompetitiveMonitor()
        
        point = CompetitorPricePoint(
            competitor="Test",
            service="analytics",
            price=100.0,
            currency="USD",
            unit="per_request",
            timestamp=datetime.now(),
            source_url="https://test.com",
        )
        
        key = "Test_per_request"
        if key not in monitor.price_history:
            monitor.price_history[key] = []
        monitor.price_history[key].append(point)
        
        assert len(monitor.price_history[key]) == 1
        assert monitor.price_history[key][0].price == 100.0


# ============================================================================
# G. MARKET TRENDS
# ============================================================================

class TestMarketTrends:
    """HIGH: Must detect and track market trends."""

    def test_creates_market_trend(self):
        """HIGH: Must create trend with all fields."""
        trend = MarketTrend(
            trend_type="price_change",
            direction="up",
            magnitude=15.0,
            affected_services=["crm"],
            confidence=0.85,
            detected_at=datetime.now(UTC),
        )
        
        assert trend.trend_type == "price_change"
        assert trend.direction == "up"
        assert trend.magnitude == 15.0
        assert trend.confidence == 0.85

    def test_tracks_market_trends(self):
        """HIGH: Monitor must track market trends."""
        monitor = CompetitiveMonitor()
        
        trend = MarketTrend(
            trend_type="promotion",
            direction="down",
            magnitude=50.0,
            affected_services=["marketing"],
            confidence=0.9,
            detected_at=datetime.now(UTC),
        )
        
        monitor.market_trends.append(trend)
        
        assert len(monitor.market_trends) == 1


# ============================================================================
# H. HTTP CLIENT INJECTION
# ============================================================================

class TestHttpClientInjection:
    """CRITICAL: Must support DI for testability."""

    def test_uses_injected_http_client(self):
        """CRITICAL: Must use injected HTTP client."""
        monitor = CompetitiveMonitor()
        mock_client = MagicMock()
        
        monitor.set_http_client(mock_client)
        
        assert monitor._http_client is mock_client

    def test_uses_factory_when_none_injected(self):
        """HIGH: Must use factory to create client."""
        mock_factory = MagicMock()
        mock_client = MagicMock()
        mock_factory.return_value = mock_client
        
        config = CompetitiveIntelligenceConfig(http_client_factory=mock_factory)
        monitor = CompetitiveMonitor(config=config)
        
        client = monitor._get_http_client()
        
        mock_factory.assert_called_once()
        assert client is mock_client


# ============================================================================
# I. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_competitor_price_point_dataclass(self):
        """CRITICAL: CompetitorPricePoint must have required fields."""
        point = CompetitorPricePoint(
            competitor="Test",
            service="test",
            price=1.0,
            currency="USD",
            unit="test",
            timestamp=datetime.now(),
            source_url="https://test.com",
        )
        
        assert hasattr(point, "competitor")
        assert hasattr(point, "price")
        assert hasattr(point, "currency")

    def test_market_trend_dataclass(self):
        """CRITICAL: MarketTrend must have required fields."""
        trend = MarketTrend(
            trend_type="test",
            direction="stable",
            magnitude=0.0,
            affected_services=[],
            confidence=1.0,
            detected_at=datetime.now(UTC),
        )
        
        assert hasattr(trend, "trend_type")
        assert hasattr(trend, "detected_at")

    def test_add_competitor_returns_bool(self):
        """CRITICAL: add_competitor must return bool."""
        monitor = CompetitiveMonitor()
        
        result = monitor.add_competitor(name="Test", url="https://test.com")
        
        assert isinstance(result, bool)

    def test_remove_competitor_returns_bool(self):
        """CRITICAL: remove_competitor must return bool."""
        monitor = CompetitiveMonitor()
        monitor.add_competitor(name="Test", url="https://test.com")
        
        result = monitor.remove_competitor("Test")
        
        assert isinstance(result, bool)
