import pytest
from datetime import datetime
from backend.services.indian_market_calibration import (
    IndianMarketCalendar,
    calibrate_forecast,
    get_forecast_factors,
    FestivalData,
    CityData,
)


def test_festival_data_dataclass():
    """Test FestivalData dataclass."""
    f = FestivalData("Test", "2026-01-01", 1.5, 5, "north")
    assert f.name == "Test"
    assert f.impact == 1.5


def test_city_data_dataclass():
    """Test CityData dataclass."""
    c = CityData("Test City", 1, 1.2, ["fest1"])
    assert c.name == "Test City"
    assert c.tier == 1


def test_get_festival_impact():
    """Test festival impact calculation."""
    # Diwali 2026-11-12, impact 2.5, duration 15
    diwali_date = datetime(2026, 11, 15)

    # Case 1: Mumbai (observes Diwali)
    impact = IndianMarketCalendar.get_festival_impact(diwali_date, "mumbai", "general")
    assert impact == 2.5

    # Case 2: Jewelry business boost (Diwali 3.0x boost)
    # Total impact = 2.5 (festival) * 3.0 (business) = 7.5
    impact_jewelry = IndianMarketCalendar.get_festival_impact(
        diwali_date, "mumbai", "jewelry"
    )
    assert impact_jewelry == 7.5

    # Case 3: Chennai (observes Diwali)
    impact_chennai = IndianMarketCalendar.get_festival_impact(
        diwali_date, "chennai", "general"
    )
    assert impact_chennai == 2.5

    # Case 4: No festival
    no_fest_date = datetime(2026, 6, 1)
    impact_none = IndianMarketCalendar.get_festival_impact(
        no_fest_date, "mumbai", "general"
    )
    assert impact_none == 1.0

    # Case 5: City not found
    impact_unknown = IndianMarketCalendar.get_festival_impact(
        diwali_date, "unknown_city", "general"
    )
    assert impact_unknown == 1.0

    # Case 6: Festival not observed in city
    # Pongal (2026-01-14) in Delhi (not in delhi.festivals)
    pongal_date = datetime(2026, 1, 15)
    impact_delhi_pongal = IndianMarketCalendar.get_festival_impact(
        pongal_date, "delhi", "general"
    )
    assert impact_delhi_pongal == 1.0


def test_payday_boost():
    """Test payday boost logic."""
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 1)) == 1.25
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 2)) == 1.25
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 15)) == 1.20
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 14)) == 1.10
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 16)) == 1.10
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 28)) == 0.85
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 25)) == 0.90
    assert IndianMarketCalendar.get_payday_boost(datetime(2026, 1, 10)) == 1.0


def test_weather_impact():
    """Test weather impact adjustments."""
    # Monsoon
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 7, 15), "mumbai") == 0.90
    )
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 7, 15), "delhi") == 1.0
    )  # Not a monsoon dip city

    # Winter wedding season
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 12, 1), "delhi") == 1.15
    )
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 12, 1), "bangalore")
        == 1.0
    )  # South

    # Summer heat
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 5, 1), "delhi") == 0.95
    )
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 5, 1), "bangalore")
        == 1.0
    )

    # Default
    assert (
        IndianMarketCalendar.get_weather_impact(datetime(2026, 10, 1), "mumbai") == 1.0
    )


def test_calibrate_forecast():
    """Test full calibration flow."""
    base_forecast = [100.0, 200.0]
    dates = [
        datetime(2026, 11, 15),  # Diwali (+ festival_mult)
        datetime(2026, 6, 15),  # Payday mid-month
    ]

    calibrated, factors = IndianMarketCalendar.calibrate_forecast(
        base_forecast, dates, "mumbai", "general"
    )

    assert len(calibrated) == 2
    # Diwali mumbai impact = 2.5. City mult = 1.3. Payday 15th = 1.2.
    # Total = min(2.5 * 1.2 * 1.0 * 1.3, 5.0) = min(3.9, 5.0) = 3.9
    assert calibrated[0] == pytest.approx(100.0 * 3.9)
    assert len(factors) > 0


def test_identify_key_factors_branches():
    """Test all branches in identify_key_factors."""
    # 1. Payday dip (28th)
    dates_dip = [datetime(2026, 1, 28)]
    factors_dip = IndianMarketCalendar.identify_key_factors(
        dates_dip, "mumbai", "general"
    )
    assert any("dip" in f["description"] for f in factors_dip)

    # 2. Weather boost (Wedding season in Delhi)
    dates_wedding = [datetime(2026, 12, 1)]
    factors_weather = IndianMarketCalendar.identify_key_factors(
        dates_wedding, "delhi", "general"
    )
    assert any("Wedding" in f["description"] for f in factors_weather)

    # 3. Weather dip (Monsoon in Mumbai)
    dates_monsoon = [datetime(2026, 7, 15)]
    factors_monsoon = IndianMarketCalendar.identify_key_factors(
        dates_monsoon, "mumbai", "general"
    )
    assert any("Monsoon" in f["description"] for f in factors_monsoon)


def test_get_city_multiplier_not_found():
    """Test city multiplier for unknown city."""
    assert IndianMarketCalendar.get_city_multiplier("atlantis") == 1.0
    """Test factor identification."""
    dates = [datetime(2026, 11, 15), datetime(2026, 1, 1)]
    factors = IndianMarketCalendar.identify_key_factors(dates, "mumbai", "general")
    assert len(factors) > 0
    assert any(f["type"] == "festival" for f in factors)
    assert any(f["type"] == "payday" for f in factors)


def test_get_festival_calendar():
    """Test festival calendar retrieval."""
    cal = IndianMarketCalendar.get_festival_calendar()
    assert len(cal) > 0
    assert cal[0]["name"] == "Pongal"  # Sorted by date


def test_get_city_insights():
    """Test city insights."""
    insights = IndianMarketCalendar.get_city_insights("mumbai")
    assert insights["city"] == "Mumbai"
    assert "Oct-Nov" in insights["peak_seasons"][0]

    # Kerala festival (Onam)
    kolkata_insights = IndianMarketCalendar.get_city_insights("kolkata")
    assert "Durga Puja" in [f["name"] for f in kolkata_insights["festival_details"]]

    # Error case
    error = IndianMarketCalendar.get_city_insights("atlantis")
    assert "error" in error


def test_convenience_functions():
    """Test global convenience functions."""
    base = [100.0]
    dates = [datetime(2026, 1, 10)]
    cal = calibrate_forecast(base, dates, "mumbai", "general")
    assert len(cal) == 1

    factors = get_forecast_factors(dates, "mumbai", "general")
    assert isinstance(factors, list)


def test_peak_seasons_branches():
    """Test city-specific peak season branches."""
    assert "Pongal" in " ".join(IndianMarketCalendar._get_peak_seasons("chennai"))
    assert "Durga Puja" in " ".join(IndianMarketCalendar._get_peak_seasons("kolkata"))
    assert "Wedding season" in " ".join(IndianMarketCalendar._get_peak_seasons("delhi"))
    assert "Wedding season" not in " ".join(
        IndianMarketCalendar._get_peak_seasons("chennai")
    )
