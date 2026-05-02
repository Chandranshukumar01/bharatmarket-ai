"""Unit tests for Competitive Intelligence and Dynamic Pricing Engine."""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from backend.services.competitive_intelligence import (
    CompetitiveMonitor,
    DynamicPricingEngine,
    CompetitorPricePoint,
)


@pytest.fixture
def comp_monitor():
    return CompetitiveMonitor()


@pytest.fixture
def engine(comp_monitor):
    return DynamicPricingEngine(competitive_monitor=comp_monitor)


def test_add_remove_competitor(comp_monitor):
    """Test adding and removing competitors with deduplication."""
    # Add new
    assert comp_monitor.add_competitor("CompA", "https://compa.com") is True
    assert "compa.com" in comp_monitor.get_monitored_domains()

    # Add duplicate domain
    assert comp_monitor.add_competitor("CompA-Alt", "https://compa.com/other") is False

    # Remove
    assert comp_monitor.remove_competitor("CompA") is True
    assert "compa.com" not in comp_monitor.get_monitored_domains()
    assert comp_monitor.remove_competitor("NonExistent") is False


def test_validate_domain(comp_monitor):
    """Test domain extraction logic."""
    assert (
        comp_monitor._validate_and_extract_domain("https://MumbaiShop.in/pricing")
        == "mumbaishop.in"
    )
    with pytest.raises(ValueError):
        comp_monitor._validate_and_extract_domain("not-a-url")


def test_price_parsing(comp_monitor):
    """Test pricing extraction and parsing."""
    # Currency detection
    assert comp_monitor._detect_currency("₹500") == "INR"
    assert comp_monitor._detect_currency("$10") == "USD"
    assert comp_monitor._detect_currency("EUR 15") == "EUR"

    # Unit detection
    assert comp_monitor._detect_unit("₹500/month") == "per_month"
    assert comp_monitor._detect_unit("Annual plan: ₹5000") == "per_year"
    assert comp_monitor._detect_unit("Per request cost: ₹5") == "per_request"

    # Price text parsing
    parsed = comp_monitor._parse_price_text("Special Offer: ₹1,250.50 per month")
    assert parsed["amount"] == 1250.5
    assert parsed["currency"] == "INR"
    assert parsed["unit"] == "per_month"

    assert comp_monitor._parse_price_text("No price here") is None


@patch("backend.services.competitive_intelligence.BeautifulSoup")
def test_extract_pricing_and_services(mock_bs, comp_monitor):
    """Test extraction from BeautifulSoup objects."""
    mock_soup = MagicMock()
    # Mock price elements
    mock_price_el = MagicMock()
    mock_price_el.get_text.return_value = "₹1000"
    mock_soup.select.return_value = [mock_price_el]

    prices = comp_monitor._extract_pricing(mock_soup)
    assert len(prices) > 0
    assert prices[0]["amount"] == 1000.0

    # Mock feature elements
    mock_feat_el = MagicMock()
    mock_feat_el.get_text.return_value = "AI Campaign Generation"
    mock_soup.select.return_value = [mock_feat_el]

    services = comp_monitor._extract_services(mock_soup)
    assert "ai campaign generation" in services


@pytest.mark.asyncio
async def test_ssrf_protection(comp_monitor):
    """Test SSRF protection in scraper."""
    # Local IP blocked
    result = await comp_monitor._scrape_competitor({"url": "http://127.0.0.1/pricing"})
    assert result["error"] == "Invalid URL destination"

    # Private IP blocked
    with patch("socket.gethostbyname", return_value="192.168.1.1"):
        result = await comp_monitor._scrape_competitor(
            {"url": "http://internal-service/pricing"}
        )
        assert result["error"] == "Invalid URL destination"


@pytest.mark.asyncio
async def test_pricing_engine_multipliers(engine):
    """Test dynamic pricing multipliers logic."""
    # City tiers
    assert engine._get_city_tier("Mumbai") == "tier1"
    assert engine._get_city_tier("Ahmedabad") == "tier2"
    assert engine._get_city_tier("SmallTown") == "tier3"

    # Segment multipliers
    assert engine._get_segment_multiplier("standard") == 1.0
    assert engine._get_segment_multiplier("premium") == 0.9
    assert engine._get_segment_multiplier("enterprise") == 0.8

    # Time multipliers (mocking datetime)
    with patch("backend.services.competitive_intelligence.datetime") as mock_dt:
        # Business hours
        mock_dt.now.return_value = datetime(2026, 3, 11, 14, 0)  # Wednesday 2 PM
        assert engine._get_time_multiplier() == 1.0

        # Weekend
        mock_dt.now.return_value = datetime(2026, 3, 15, 14, 0)  # Sunday 2 PM
        assert engine._get_time_multiplier() == 0.85


@pytest.mark.asyncio
async def test_get_optimal_price(engine, comp_monitor):
    """Test full optimal price calculation."""
    # Set up some competitor price history to trigger adjustment
    comp_monitor.price_history["comp_per_month"] = [
        CompetitorPricePoint(
            "comp", "service", 3000.0, "INR", "per_month", datetime.now(), ""
        )
    ]

    with patch("backend.services.competitive_intelligence.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 3, 11, 14, 0)  # Wed 2 PM (mult 1.0)

        res = await engine.get_optimal_price(
            "subscription_monthly", "Mumbai", "standard"
        )
        assert res["price"] == 2640.0
        assert res["currency"] == "INR"


@pytest.mark.asyncio
async def test_monitor_start_stop(comp_monitor):
    """Test start and stop functionality."""
    try:
        # Mock scan to avoid real network call
        with patch.object(
            comp_monitor, "scan_competitors", new_callable=AsyncMock
        ) as mock_scan:
            await comp_monitor.start()
            assert comp_monitor.running is True
            assert comp_monitor._task is not None

            await comp_monitor.stop()
            assert comp_monitor.running is False
    finally:
        await comp_monitor.stop()


@pytest.mark.asyncio
async def test_detect_price_changes_and_alerts(comp_monitor):
    """Test price change detection and alerting logic."""
    comp_monitor.price_history["comp_unit"] = [
        CompetitorPricePoint(
            "comp", "s", 100.0, "INR", "unit", datetime.now() - timedelta(days=1), ""
        ),
        CompetitorPricePoint(
            "comp", "s", 150.0, "INR", "unit", datetime.now(), ""
        ),  # 50% increase
    ]

    with patch.object(
        comp_monitor, "_send_alert", new_callable=AsyncMock
    ) as mock_alert:
        await comp_monitor._detect_price_changes("comp")
        assert len(comp_monitor.market_trends) > 0
        assert comp_monitor.market_trends[-1].direction == "up"
        mock_alert.assert_called_once()


@pytest.mark.asyncio
async def test_scrape_competitor_content_limits(comp_monitor):
    """Test scraper handling of large payloads and errors."""
    from backend.services.competitive_intelligence import BeautifulSoup

    if BeautifulSoup is None:
        pytest.skip("BS4 missing")

    mock_resp = MagicMock()
    mock_resp.headers = {"Content-Length": str(10 * 1024 * 1024)}  # 10MB

    with patch("httpx.AsyncClient.stream") as mock_stream:
        mock_ctx = MagicMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_stream.return_value = mock_ctx

        result = await comp_monitor._scrape_competitor({"url": "https://large.com"})
        assert result["error"] == "Payload too large"


@pytest.mark.asyncio
async def test_scrape_competitor_success(comp_monitor):
    """Test successful scraper path."""
    from backend.services.competitive_intelligence import BeautifulSoup

    if BeautifulSoup is None:
        pytest.skip("BS4 missing")

    mock_resp = MagicMock()
    mock_resp.headers = {"Content-Length": "100"}
    mock_resp.aiter_text.return_value = AsyncMock_Iterator(
        ["<html><body><div class='price'>₹500</div></body></html>"]
    )

    with patch("httpx.AsyncClient.stream") as mock_stream:
        mock_ctx = MagicMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_stream.return_value = mock_ctx

        result = await comp_monitor._scrape_competitor({"url": "https://ok.com"})
        assert "pricing" in result
        assert result["pricing"][0]["amount"] == 500.0


@pytest.mark.asyncio
async def test_scrape_competitor_errors(comp_monitor):
    """Test various error paths in scrape_competitor."""
    # Invalid scheme
    result = await comp_monitor._scrape_competitor({"url": "ftp://example.com"})
    assert result["error"] == "Invalid URL"

    # DNS resolution failure
    with patch("socket.gethostbyname", side_effect=Exception("DNS Error")):
        result = await comp_monitor._scrape_competitor(
            {"url": "https://unresolved.com"}
        )
        assert "error" in result


@pytest.mark.asyncio
async def test_scrape_competitor_truncation(comp_monitor):
    """Test truncation of large responses."""
    from backend.services.competitive_intelligence import BeautifulSoup

    if BeautifulSoup is None:
        pytest.skip("BS4 missing")

    mock_resp = MagicMock()
    mock_resp.headers = {}
    mock_resp.aiter_text.return_value = AsyncMock_Iterator(["A" * (3 * 1024 * 1024)])

    with patch("httpx.AsyncClient.stream") as mock_stream:
        mock_ctx = MagicMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_stream.return_value = mock_ctx

        result = await comp_monitor._scrape_competitor({"url": "https://huge.com"})
        assert "pricing" in result


class AsyncMock_Iterator:
    def __init__(self, items):
        self.items = items

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self.items:
            raise StopAsyncIteration
        return self.items.pop(0)


@pytest.mark.asyncio
async def test_global_helpers():
    """Test global service getters and start/stop functions."""
    from backend.services.competitive_intelligence import (
        get_competitive_monitor,
        get_pricing_engine,
        start_competitive_intelligence,
        stop_competitive_intelligence,
    )

    m = get_competitive_monitor()
    assert m is not None
    e = get_pricing_engine()
    assert e is not None

    with patch.object(m, "start", new_callable=AsyncMock) as mock_start, patch.object(
        m, "stop", new_callable=AsyncMock
    ) as mock_stop:
        await start_competitive_intelligence()
        mock_start.assert_called_once()
        await stop_competitive_intelligence()
        mock_stop.assert_called_once()


def test_price_calculation_edge_cases(engine):
    """Test pricing calculation logic branches."""
    assert engine._calculate_competitor_adjustment(100.0, None) == 0.0
    assert engine._calculate_competitor_adjustment(140.0, 100.0) == -0.10
    assert engine._calculate_competitor_adjustment(70.0, 100.0) == 0.10
    assert engine._calculate_competitor_adjustment(100.0, 100.0) == 0.0


def test_time_multiplier_branches(engine):
    """Test evening and night multipliers."""
    with patch("backend.services.competitive_intelligence.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 3, 11, 20, 0)
        assert engine._get_time_multiplier() == 0.9
        mock_dt.now.return_value = datetime(2026, 3, 11, 23, 0)
        assert engine._get_time_multiplier() == 0.8


def test_detect_currency_branches(comp_monitor):
    """Test all currency detection branches."""
    assert comp_monitor._detect_currency("price in USD") == "USD"
    assert comp_monitor._detect_currency("price in EUR") == "EUR"
    assert comp_monitor._detect_currency("price in GBP") == "GBP"
    assert comp_monitor._detect_currency("price in bitcorn") == "INR"


def test_bs4_missing_fallback():
    """Test behavior when BeautifulSoup is missing."""
    with patch("backend.services.competitive_intelligence.BeautifulSoup", None):
        monitor = CompetitiveMonitor()
        res = asyncio.run(monitor._scrape_competitor({"url": "https://any.com"}))
        assert "pricing" in res
        assert res["pricing"] == []


@pytest.mark.asyncio
async def test_monitoring_loop_logic(comp_monitor):
    """Test the monitoring loop including exceptions and sleep."""
    comp_monitor.running = True
    # Mocking sleep to avoid real waiting
    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep, patch.object(
        comp_monitor,
        "scan_competitors",
        side_effect=[Exception("Scan failed"), asyncio.CancelledError()],
    ):
        await comp_monitor._monitoring_loop()
        assert mock_sleep.call_count >= 1


@pytest.mark.asyncio
async def test_scrape_competitor_exception_handling(comp_monitor):
    """Test exception handling during scraping."""
    from backend.services.competitive_intelligence import BeautifulSoup

    if BeautifulSoup is None:
        pytest.skip("BS4 missing")

    with patch(
        "httpx.AsyncClient.stream", side_effect=Exception("Connection exploded")
    ):
        result = await comp_monitor._scrape_competitor({"url": "https://fail.com"})
        assert result["error"] == "Connection exploded"


def test_extract_pricing_exception(comp_monitor):
    """Test exception handling in extract_pricing."""
    mock_soup = MagicMock()
    mock_el = MagicMock()
    mock_el.get_text.side_effect = Exception("Boom")
    mock_soup.select.return_value = [mock_el]

    # Should not raise exception
    res = comp_monitor._extract_pricing(mock_soup)
    assert res == []


def test_parse_price_text_exception(comp_monitor):
    """Test exception handling in parse_price_text."""
    # Force a ValueError by mocking float() or similar if possible,
    # but the current code handles float conversion errors already.
    # Lines 355-356: except ValueError: continue
    # This happens if amount_str is not a number.

    with patch("re.search") as mock_search:
        mock_match = MagicMock()
        mock_match.group.return_value = "not-a-number"
        mock_search.return_value = mock_match

        res = comp_monitor._parse_price_text("₹not-a-number")
        assert res is None


def test_extract_promotions_long_text(comp_monitor):
    """Test promotion filter for long text."""
    from bs4 import BeautifulSoup

    html = f"<div>{'A' * 300} discount</div>"  # > 200 chars
    soup = BeautifulSoup(html, "html.parser")
    res = comp_monitor._extract_promotions(soup)
    assert res == []


def test_pricing_engine_empty_history(engine):
    """Test pricing engine with empty history."""
    res = asyncio.run(engine._get_competitor_avg("any"))
    assert res is None

    res = engine.get_pricing_dashboard()
    assert res["competitive_summary"]["competitors_tracked"] == 0


def test_summaries(comp_monitor, engine):
    """Test summary generation."""
    comp_monitor.add_competitor("TestComp", "https://test.com")
    comp_monitor.price_history["TestComp_unit"] = [
        CompetitorPricePoint("TestComp", "s", 100.0, "INR", "unit", datetime.now(), "")
    ]

    pos = comp_monitor.get_competitive_positioning()
    assert pos["total_competitors"] > 0

    dash = engine.get_pricing_dashboard()
    assert "base_prices" in dash
    assert "competitive_summary" in dash
    assert dash["competitive_summary"]["competitors_tracked"] > 0
