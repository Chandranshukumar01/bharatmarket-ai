import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timedelta
from backend.services.competitive_intelligence import (
    CompetitiveMonitor,
    DynamicPricingEngine,
    CompetitorPricePoint,
    get_competitive_monitor,
    get_pricing_engine,
    start_competitive_intelligence,
    stop_competitive_intelligence,
)


@pytest.fixture
def monitor():
    return CompetitiveMonitor()


@pytest.fixture
def engine(monitor):
    return DynamicPricingEngine(monitor)


@pytest.mark.asyncio
async def test_monitor_init_and_defaults(monitor):
    assert len(monitor.competitors) > 0
    assert "HubSpotIndia" in [c["name"] for c in monitor.competitors]
    assert monitor.running is False


def test_validate_and_extract_domain(monitor):
    assert (
        monitor._validate_and_extract_domain("https://google.com/search")
        == "google.com"
    )
    with pytest.raises(ValueError):
        monitor._validate_and_extract_domain("not-a-url")


def test_add_remove_competitor(monitor):
    # Add
    assert monitor.add_competitor("TestComp", "https://test.com") is True
    assert "test.com" in monitor.get_monitored_domains()
    # Duplicate
    assert monitor.add_competitor("TestComp2", "https://test.com") is False
    # Remove
    assert monitor.remove_competitor("TestComp") is True
    assert "test.com" not in monitor.get_monitored_domains()
    # Remove non-existent (line 120)
    assert monitor.remove_competitor("NonExistent") is False


@pytest.mark.asyncio
async def test_monitor_start_stop(monitor):
    # start (lines 189-194)
    await monitor.start()
    assert monitor.running is True
    assert monitor._task is not None
    # double start
    await monitor.start()

    # stop (lines 198-205)
    await monitor.stop()
    assert monitor.running is False
    # stop again
    await monitor.stop()


@pytest.mark.asyncio
async def test_monitoring_loop_error_handling(monitor):
    monitor.scan_interval = 0.1
    with patch.object(monitor, "scan_competitors", side_effect=Exception("Scan Fail")):
        with patch("asyncio.sleep", side_effect=[None, asyncio.CancelledError()]):
            await monitor._monitoring_loop()
            # Loop should log error and retry (lines 209-217)


@pytest.mark.asyncio
async def test_scan_competitors(monitor):
    # Setup active competitor
    comp = monitor.competitors[3]  # HubSpot
    comp["active"] = True

    with patch.object(
        monitor, "_scrape_competitor", return_value={"pricing": []}
    ) as mock_scrape:
        with patch.object(monitor, "_analyze_and_store") as mock_analyze:
            await monitor.scan_competitors()
            mock_scrape.assert_awaited()
            mock_analyze.assert_awaited()


@pytest.mark.asyncio
async def test_scrape_competitor_bs4_missing(monitor):
    # Mock BeautifulSoup missing (line 233-241)
    with patch("backend.services.competitive_intelligence.BeautifulSoup", None):
        res = await monitor._scrape_competitor({"url": "https://test.com"})
        assert "pricing" in res
        assert res["html_hash"] == 0


@pytest.mark.asyncio
async def test_scrape_competitor_ssrf_and_errors(monitor):
    # SSRF Private IP (lines 254-259)
    with patch("socket.gethostbyname", return_value="127.0.0.1"):
        res = await monitor._scrape_competitor(
            {"url": "http://127.0.0.1", "name": "Local"}
        )
        # The code returns "Invalid URL destination" for private IPs (line 259)
        assert res["error"] == "Invalid URL destination"

    # Invalid Scheme (lines 250-251)
    # The try/except block at line 248 catches the ValueError and returns "Invalid URL" at line 264
    res = await monitor._scrape_competitor({"url": "ftp://test.com", "name": "FTP"})
    assert res["error"] == "Invalid URL"

    # Payload too large (lines 276-280)
    mock_resp = MagicMock()
    mock_resp.headers = {"Content-Length": str(5 * 1024 * 1024)}  # 5MB

    class AsyncContext:
        async def __aenter__(self):
            return mock_resp

        async def __aexit__(self, *args):
            pass

    with patch("httpx.AsyncClient.stream", return_value=AsyncContext()):
        res = await monitor._scrape_competitor({"url": "https://large.com"})
        assert res["error"] == "Payload too large"


@pytest.mark.asyncio
async def test_scrape_competitor_success(monitor):
    html = "<html><div class='price'>₹500/month</div><div class='service'>Analytics</div></html>"

    mock_resp = MagicMock()
    mock_resp.headers = {}

    async def aiter_text():
        yield html

    mock_resp.aiter_text = aiter_text

    class AsyncContext:
        async def __aenter__(self):
            return mock_resp

        async def __aexit__(self, *args):
            pass

    with patch("httpx.AsyncClient.stream", return_value=AsyncContext()):
        res = await monitor._scrape_competitor({"url": "https://ok.com", "name": "OK"})
        assert res["html_hash"] is not None
        assert len(res["pricing"]) > 0
        assert "analytics" in res["services"][0]


def test_extract_and_parse_pricing(monitor):
    from bs4 import BeautifulSoup

    html = """
    <div class='plan-price'>$99/year</div>
    <div class='cost'>₹1,500 monthly</div>
    <div class='pricing-amount'>€10</div>
    <div class='amount'>£50 per request</div>
    """
    soup = BeautifulSoup(html, "html.parser")
    prices = monitor._extract_pricing(soup)
    assert len(prices) >= 4

    # Test specific parsing (lines 335-371)
    p1 = monitor._parse_price_text("$99/year")
    assert p1["amount"] == 99.0
    assert p1["currency"] == "USD"
    assert p1["unit"] == "per_year"

    p2 = monitor._parse_price_text("₹1,500 monthly")
    assert p2["amount"] == 1500.0
    assert p2["currency"] == "INR"
    assert p2["unit"] == "per_month"


def test_extract_services_and_promotions(monitor):
    from bs4 import BeautifulSoup

    html = """
    <div class='service'>Campaign generation engine</div>
    <div class='feature'>Forecast accuracy</div>
    <p>Get a 20% discount today!</p>
    <p>Seasonal sale starting now!</p>
    """
    soup = BeautifulSoup(html, "html.parser")
    services = monitor._extract_services(soup)
    assert any("campaign" in s for s in services)

    promos = monitor._extract_promotions(soup)
    assert len(promos) >= 2
    assert "discount" in promos[0]["text"]


@pytest.mark.asyncio
async def test_analyze_and_store_price_changes(monitor):
    # Store price points (lines 427-448)
    data = {
        "timestamp": datetime.now(),
        "pricing": [{"amount": 100, "currency": "INR", "unit": "per_month"}],
    }
    await monitor._analyze_and_store("TestComp", data)
    key = "TestComp_per_month"
    assert len(monitor.price_history[key]) == 1

    # Old data cutoff (lines 445-448)
    monitor.price_history[key][0].timestamp = datetime.now() - timedelta(days=40)
    await monitor._analyze_and_store("TestComp", data)
    assert len(monitor.price_history[key]) == 1  # Old one removed

    # Detect price changes (lines 455-479)
    # Add history
    monitor.price_history[key] = [
        CompetitorPricePoint(
            "TestComp",
            "unknown",
            1000,
            "INR",
            "per_month",
            datetime.now() - timedelta(days=2),
            "",
        ),
        CompetitorPricePoint(
            "TestComp",
            "unknown",
            1000,
            "INR",
            "per_month",
            datetime.now() - timedelta(days=1),
            "",
        ),
    ]
    # New price 40% higher -> 30%+ alert (line 479)
    data["pricing"] = [{"amount": 1400, "currency": "INR", "unit": "per_month"}]
    with patch.object(monitor, "_send_alert") as mock_alert:
        await monitor._analyze_and_store("TestComp", data)
        mock_alert.assert_awaited()
        assert len(monitor.market_trends) > 0


@pytest.mark.asyncio
async def test_compliance_alerts(monitor):
    # Slack alert settings check (lines 489-495)
    with patch("backend.services.competitive_intelligence.get_settings") as mock_set:
        mock_set.return_value.slack_webhook_url = (
            "https://hooks.slack.com/services/STUB"
        )
        await monitor._send_compliance_alert("Test Msg")

        # Real-ish failure (lines 504-507)
        mock_set.return_value.slack_webhook_url = "https://hooks.slack.com/real"
        with patch("aiohttp.ClientSession.post") as mock_post:
            mock_post.return_value.__aenter__.return_value.status = 404
            await monitor._send_compliance_alert("Fail Msg")

    # DPO/GRO wrappers (lines 509-517)
    with patch.object(monitor, "_send_compliance_alert") as mock_alert:
        await monitor.alert_dpo_high_risk(123, "Risk", 0.9)
        await monitor.alert_gro_grievance("T-1", "Privacy")
        assert mock_alert.call_count == 2


def test_summaries_and_positioning(monitor):
    # summary (lines 525-547)
    monitor.price_history["CompX_unit"] = [
        CompetitorPricePoint("CompX", "svc", 500, "INR", "unit", datetime.now(), "")
    ]
    summary = monitor.get_competitor_summary()
    assert summary["competitors_tracked"] >= 1
    assert "CompX" in summary["competitor_details"]

    # positioning (lines 568-590)
    pos = monitor.get_competitive_positioning()
    assert "market_position" in pos
    assert "HubSpotIndia" in pos["competitor_analysis"]


@pytest.mark.asyncio
async def test_pricing_engine(engine):
    # competitor avg (lines 735-745)
    engine.monitor.price_history["A_p"] = [
        CompetitorPricePoint("A", "s", 1000, "INR", "p", datetime.now(), "")
    ]
    avg = await engine._get_competitor_avg("campaign_generation")
    assert avg == 1000.0

    # calculate adjustment (lines 751-763)
    assert (
        engine._calculate_competitor_adjustment(1400, 1000) == -0.10
    )  # expensive -> reduce
    assert (
        engine._calculate_competitor_adjustment(700, 1000) == 0.10
    )  # cheap -> increase
    assert engine._calculate_competitor_adjustment(1000, 1000) == 0.0

    # city tier (lines 767-791)
    assert engine._get_city_tier("Mumbai") == "tier1"
    assert engine._get_city_tier("Jaipur") == "tier2"
    assert engine._get_city_tier("Patna") == "tier3"

    # time mult (lines 795-807)
    import backend.services.competitive_intelligence as ci_module
    from datetime import datetime as real_datetime

    mock_dt = MagicMock(wraps=real_datetime)
    # Configure mock_dt.now as a property or method
    mock_dt.now = MagicMock(return_value=real_datetime(2023, 1, 2, 10, 0))

    original_datetime = ci_module.datetime
    ci_module.datetime = mock_dt
    try:
        mock_dt.now.return_value = real_datetime(2023, 1, 2, 10, 0)  # Monday, 10 AM
        assert engine._get_time_multiplier() == 1.0

        mock_dt.now.return_value = real_datetime(2023, 1, 2, 20, 0)  # Evening
        assert engine._get_time_multiplier() == 0.9

        mock_dt.now.return_value = real_datetime(2023, 1, 2, 2, 0)  # Night
        assert engine._get_time_multiplier() == 0.8

        mock_dt.now.return_value = real_datetime(2023, 1, 8, 10, 0)  # Weekend (Sunday)
        assert engine._get_time_multiplier() == 0.85
    finally:
        ci_module.datetime = original_datetime

    # segment (lines 811-817)
    assert engine._get_segment_multiplier("premium") == 0.9
    assert engine._get_segment_multiplier("unknown") == 1.0

    # dashboard (line 821)
    assert "base_prices" in engine.get_pricing_dashboard()


@pytest.mark.asyncio
async def test_optimal_price_calculation(engine):
    # lines 685-710, 711-731
    res = await engine.get_optimal_price("campaign_generation", "Mumbai", "premium")
    assert res["price"] > 0
    assert res["currency"] == "INR"
    assert "breakdown" in res


@pytest.mark.asyncio
async def test_global_instances_and_helpers(monitor):
    # lines 840-862
    m = get_competitive_monitor()
    assert isinstance(m, CompetitiveMonitor)
    e = get_pricing_engine()
    assert isinstance(e, DynamicPricingEngine)

    with patch.object(
        CompetitiveMonitor, "start", new_callable=AsyncMock
    ) as mock_start:
        await start_competitive_intelligence()
        mock_start.assert_awaited()

    with patch.object(CompetitiveMonitor, "stop", new_callable=AsyncMock) as mock_stop:
        await stop_competitive_intelligence()
        mock_stop.assert_awaited()
