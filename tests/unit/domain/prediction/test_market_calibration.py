"""Comprehensive unit tests for Indian Market Calibration.

Risk Score: HIGH — 585 lines of pure domain logic with zero prior test coverage.
Focus: Festival impacts, payday boosts, weather adjustments, calibration pipeline.

This is the single highest-value untested file in the codebase.
All methods are pure Python class methods — no DB, no Redis, no LLM.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch

from apps.backend.domain.prediction.market_calibration import (
    IndianMarketCalendar,
    FestivalData,
    CityData,
    calibrate_forecast,
    get_forecast_factors,
)


# ============================================================================
# A. FESTIVAL IMPACT CALCULATIONS (CRITICAL)
# ============================================================================

class TestFestivalImpact:
    """CRITICAL: Festival multipliers drive core revenue predictions."""

    def test_diwali_impact_for_mumbai_jewelry(self):
        """
        BEHAVIOR_ID: CALIBRATE_001
        BEHAVIOR: Diwali + jewelry in Mumbai must produce massive spike.
        """
        # Diwali 2026 is Nov 12, duration 15 days
        diwali_date = datetime(2026, 11, 13)
        impact = IndianMarketCalendar.get_festival_impact(
            diwali_date, "mumbai", "jewelry"
        )
        # Diwali base = 2.5, jewelry diwali multiplier = 3.0 → 7.5x
        assert impact > 2.0, "Diwali + jewelry must produce significant boost"
        assert impact == 2.5 * 3.0  # 7.5x total

    def test_diwali_impact_for_generic_business(self):
        """
        BEHAVIOR_ID: CALIBRATE_002
        BEHAVIOR: Diwali for a non-specialized business uses base festival impact.
        """
        diwali_date = datetime(2026, 11, 14)
        impact = IndianMarketCalendar.get_festival_impact(
            diwali_date, "mumbai", "general"
        )
        # general business has no BUSINESS_SEASONALITY entry → business_boost = 1.0
        assert impact == 2.5

    def test_dhanteras_gold_buying_peak(self):
        """
        BEHAVIOR_ID: CALIBRATE_003
        BEHAVIOR: Dhanteras + jewelry is the absolute peak (4x business boost).
        """
        # Dhanteras 2026 is Nov 10, duration 2 days
        dhanteras_date = datetime(2026, 11, 10)
        impact = IndianMarketCalendar.get_festival_impact(
            dhanteras_date, "mumbai", "jewelry"
        )
        # Dhanteras base = 2.2, jewelry dhanteras multiplier = 4.0 → 8.8x
        assert impact == 2.2 * 4.0

    def test_pongal_only_affects_south_cities(self):
        """
        BEHAVIOR_ID: CALIBRATE_004
        BEHAVIOR: Pongal only affects south cities.
        """
        """HIGH: Regional festivals must respect city festival lists."""
        pongal_date = datetime(2026, 1, 15)  # Pongal Jan 14, duration 5
        # Chennai observes Pongal
        chennai_impact = IndianMarketCalendar.get_festival_impact(
            pongal_date, "chennai", "food"
        )
        assert chennai_impact > 1.0, "Chennai must observe Pongal"

        # Delhi does NOT observe Pongal
        delhi_impact = IndianMarketCalendar.get_festival_impact(
            pongal_date, "delhi", "food"
        )
        assert delhi_impact == 1.0, "Delhi must NOT observe Pongal"

    def test_durga_puja_kolkata(self):
        """
        BEHAVIOR_ID: CALIBRATE_005
        BEHAVIOR: Durga Puja is major in Kolkata (east region).
        """
        durga_date = datetime(2026, 10, 22)  # Oct 20, duration 10
        impact = IndianMarketCalendar.get_festival_impact(
            durga_date, "kolkata", "fashion"
        )
        # Kolkata observes durga_puja, base = 1.9, no fashion-specific durga multiplier
        assert impact == 1.9

    def test_no_festival_returns_baseline(self):
        """
        BEHAVIOR_ID: CALIBRATE_006
        BEHAVIOR: Non-festival dates must return 1.0 (no impact).
        """
        random_date = datetime(2026, 4, 10)  # No festival around this date
        impact = IndianMarketCalendar.get_festival_impact(
            random_date, "mumbai", "jewelry"
        )
        assert impact == 1.0

    def test_unknown_city_returns_baseline(self):
        """
        BEHAVIOR_ID: CALIBRATE_007
        BEHAVIOR: Unknown city must gracefully return 1.0.
        """
        diwali_date = datetime(2026, 11, 13)
        impact = IndianMarketCalendar.get_festival_impact(
            diwali_date, "nonexistent_city", "jewelry"
        )
        assert impact == 1.0

    def test_overlapping_festivals_uses_max(self):
        """
        BEHAVIOR_ID: CALIBRATE_008
        BEHAVIOR: When Dhanteras and Diwali overlap, take the maximum impact.
        """
        # Nov 11 could be in both Dhanteras (Nov 10, 2 days) and near Diwali (Nov 12, 15 days)
        overlap_date = datetime(2026, 11, 11)
        impact = IndianMarketCalendar.get_festival_impact(
            overlap_date, "mumbai", "jewelry"
        )
        # Dhanteras: 2.2 * 4.0 = 8.8; should use max
        assert impact >= 2.2 * 4.0

    def test_holi_food_boost(self):
        """
        BEHAVIOR_ID: CALIBRATE_009
        BEHAVIOR: Holi + food should apply food-specific multiplier.
        """
        holi_date = datetime(2026, 3, 5)  # Holi Mar 3, duration 7
        impact = IndianMarketCalendar.get_festival_impact(
            holi_date, "delhi", "food"
        )
        # Holi base = 1.8, food holi = 1.6 → 2.88
        assert impact == 1.8 * 1.6


# ============================================================================
# B. PAYDAY BOOST CYCLES (CRITICAL)
# ============================================================================

class TestPaydayBoost:
    """CRITICAL: Payday cycles directly affect send-time and revenue predictions."""

    def test_first_of_month_boost(self):
        """
        BEHAVIOR_ID: CALIBRATE_010
        BEHAVIOR: 1st of month = 25% salary boost.
        """
        date = datetime(2026, 5, 1)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.25

    def test_second_of_month_boost(self):
        """
        BEHAVIOR_ID: CALIBRATE_011
        BEHAVIOR: 2nd of month (grace period) = same 25% boost.
        """
        date = datetime(2026, 5, 2)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.25

    def test_fifteenth_boost(self):
        """
        BEHAVIOR_ID: CALIBRATE_012
        BEHAVIOR: 15th = 20% mid-month salary boost.
        """
        date = datetime(2026, 6, 15)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.20

    def test_near_payday_14th(self):
        """
        BEHAVIOR_ID: CALIBRATE_013
        BEHAVIOR: 14th anticipation = 10% boost.
        """
        date = datetime(2026, 6, 14)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.10

    def test_near_payday_16th(self):
        """
        BEHAVIOR_ID: CALIBRATE_014
        BEHAVIOR: 16th carryover = 10% boost.
        """
        date = datetime(2026, 6, 16)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.10

    def test_month_end_dip_28th(self):
        """
        BEHAVIOR_ID: CALIBRATE_015
        BEHAVIOR: Day 28+ = 15% dip (salary exhausted).
        """
        date = datetime(2026, 5, 28)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 0.85

    def test_month_end_dip_25th(self):
        """
        BEHAVIOR_ID: CALIBRATE_016
        BEHAVIOR: Day 25-27 = 10% dip.
        """
        date = datetime(2026, 5, 25)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 0.90

    def test_mid_month_neutral(self):
        """
        BEHAVIOR_ID: CALIBRATE_017
        BEHAVIOR: Regular mid-month day returns 1.0 (no effect).
        """
        date = datetime(2026, 5, 10)
        boost = IndianMarketCalendar.get_payday_boost(date)
        assert boost == 1.0


# ============================================================================
# C. WEATHER IMPACT (HIGH)
# ============================================================================

class TestWeatherImpact:
    """HIGH: Weather-based adjustments for monsoon and wedding seasons."""

    def test_monsoon_dip_mumbai_july(self):
        """HIGH: Mumbai in July (peak monsoon) = 10% dip."""
        date = datetime(2026, 7, 15)
        impact = IndianMarketCalendar.get_weather_impact(date, "mumbai")
        assert impact == 0.90

    def test_monsoon_dip_chennai_august(self):
        """HIGH: Chennai in August (peak monsoon) = 10% dip."""
        date = datetime(2026, 8, 10)
        impact = IndianMarketCalendar.get_weather_impact(date, "chennai")
        assert impact == 0.90

    def test_winter_wedding_season_delhi(self):
        """HIGH: Delhi Nov-Feb = 15% wedding season boost."""
        date = datetime(2026, 11, 20)
        impact = IndianMarketCalendar.get_weather_impact(date, "delhi")
        assert impact == 1.15

    def test_summer_heat_delhi(self):
        """MEDIUM: Delhi April-June = 5% heat dip."""
        date = datetime(2026, 5, 15)
        impact = IndianMarketCalendar.get_weather_impact(date, "delhi")
        assert impact == 0.95

    def test_no_weather_impact_bangalore_march(self):
        """MEDIUM: Bangalore in March has no special weather effect."""
        date = datetime(2026, 3, 15)
        impact = IndianMarketCalendar.get_weather_impact(date, "bangalore")
        assert impact == 1.0

    def test_unknown_city_no_impact(self):
        """EDGE: Unknown city defaults to no weather impact."""
        date = datetime(2026, 7, 15)
        impact = IndianMarketCalendar.get_weather_impact(date, "timbuktu")
        assert impact == 1.0


# ============================================================================
# D. CITY MULTIPLIER (HIGH)
# ============================================================================

class TestCityMultiplier:
    """HIGH: City tier multipliers affect all forecasts."""

    def test_mumbai_tier1_multiplier(self):
        """CRITICAL: Mumbai Tier 1 = 1.3x."""
        mult = IndianMarketCalendar.get_city_multiplier("mumbai")
        assert mult == 1.3

    def test_delhi_tier1_multiplier(self):
        """CRITICAL: Delhi Tier 1 = 1.2x."""
        mult = IndianMarketCalendar.get_city_multiplier("delhi")
        assert mult == 1.2

    def test_kolkata_tier2_multiplier(self):
        """HIGH: Kolkata Tier 2 = 0.95x."""
        mult = IndianMarketCalendar.get_city_multiplier("kolkata")
        assert mult == 0.95

    def test_ahmedabad_tier3_multiplier(self):
        """HIGH: Ahmedabad Tier 3 = 0.9x."""
        mult = IndianMarketCalendar.get_city_multiplier("ahmedabad")
        assert mult == 0.9

    def test_unknown_city_returns_1(self):
        """EDGE: Unknown city defaults to 1.0x."""
        mult = IndianMarketCalendar.get_city_multiplier("atlantis")
        assert mult == 1.0

    def test_case_insensitive_lookup(self):
        """HIGH: City lookup is case-insensitive."""
        mult = IndianMarketCalendar.get_city_multiplier("MUMBAI")
        assert mult == 1.3


# ============================================================================
# E. CALIBRATE FORECAST PIPELINE (CRITICAL)
# ============================================================================

class TestCalibrateForcast:
    """CRITICAL: End-to-end calibration pipeline correctness."""

    def setup_method(self):
        """Clear cities cache before each test to avoid state leakage."""
        if hasattr(IndianMarketCalendar, "_cities_cache"):
            del IndianMarketCalendar._cities_cache

    def test_basic_calibration_applies_city_multiplier(self):
        """CRITICAL: Calibration must at minimum apply city multiplier."""
        # Use a neutral date (no festival, no payday, no weather)
        dates = [datetime(2026, 4, 10)]
        base_forecast = [1000.0]

        calibrated, factors = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "mumbai", "general"
        )

        # Mumbai multiplier = 1.3, all others = 1.0
        assert len(calibrated) == 1
        assert calibrated[0] == pytest.approx(1300.0, rel=0.01)

    def test_calibration_caps_at_5x(self):
        """CRITICAL: SPEC — combined multiplier must not exceed 5.0x."""
        # Dhanteras + jewelry + Mumbai = extreme multiplier
        # 2.2 (dhanteras) * 4.0 (jewelry) * 1.3 (mumbai) = 11.44 → capped at 5.0
        dates = [datetime(2026, 11, 10)]
        base_forecast = [1000.0]

        calibrated, _ = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "mumbai", "jewelry"
        )

        assert calibrated[0] <= 5000.0, "Calibrated value must be capped at 5x"

    def test_negative_values_clamped_to_zero(self):
        """CRITICAL: SPEC-MC8 — Calibrated values must NEVER be negative."""
        dates = [datetime(2026, 4, 10)]
        base_forecast = [-500.0]  # Negative input (edge case)

        calibrated, _ = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "mumbai", "general"
        )

        assert calibrated[0] >= 0.0, "Negative calibrated values are forbidden"

    def test_multiple_day_calibration(self):
        """HIGH: Multi-day forecast calibrates each day independently."""
        dates = [
            datetime(2026, 5, 1),   # Payday boost = 1.25
            datetime(2026, 5, 10),  # Neutral
            datetime(2026, 5, 28),  # Month-end dip = 0.85
        ]
        base_forecast = [1000.0, 1000.0, 1000.0]

        calibrated, _ = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "pune", "general"
        )

        assert len(calibrated) == 3
        # Pune multiplier = 1.05
        assert calibrated[0] > calibrated[1], "Payday day should be higher"
        assert calibrated[2] < calibrated[1], "Month-end should be lower"

    def test_factors_log_captures_significant_adjustments(self):
        """HIGH: Factor log should capture adjustments > 20%."""
        # Payday (1.25) * mumbai (1.3) = 1.625 → > 20% from 1.0
        dates = [datetime(2026, 5, 1)]
        base_forecast = [1000.0]

        _, factors = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "mumbai", "general"
        )

        assert len(factors) > 0, "Significant adjustments should be logged"
        assert "total_multiplier" in factors[0]

    def test_convenience_function_calibrate_forecast(self):
        """MEDIUM: Module-level convenience function works correctly."""
        dates = [datetime(2026, 4, 10)]
        base = [1000.0]

        result = calibrate_forecast(base, dates, "mumbai", "general")

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] == pytest.approx(1300.0, rel=0.01)


# ============================================================================
# F. IDENTIFY KEY FACTORS (HIGH)
# ============================================================================

class TestIdentifyKeyFactors:
    """HIGH: Factor identification for forecast explainability."""

    def test_identifies_festival_factor(self):
        """HIGH: Must identify active festival as a key factor."""
        dates = [datetime(2026, 11, 13)]  # During Diwali
        factors = IndianMarketCalendar.identify_key_factors(
            dates, "mumbai", "jewelry"
        )

        assert len(factors) > 0
        festival_factors = [f for f in factors if f["type"] == "festival"]
        assert len(festival_factors) > 0
        assert "Diwali" in festival_factors[0]["name"]

    def test_identifies_payday_factor(self):
        """HIGH: Must identify payday boost/dip."""
        dates = [datetime(2026, 5, 1)]  # Payday
        factors = IndianMarketCalendar.identify_key_factors(
            dates, "mumbai", "general"
        )

        payday_factors = [f for f in factors if f["type"] == "payday"]
        assert len(payday_factors) > 0
        assert payday_factors[0]["impact"] > 1.0

    def test_identifies_month_end_dip(self):
        """HIGH: Must identify month-end salary exhaustion."""
        dates = [datetime(2026, 5, 28)]
        factors = IndianMarketCalendar.identify_key_factors(
            dates, "mumbai", "general"
        )

        dip_factors = [f for f in factors if f["type"] == "payday"]
        assert len(dip_factors) > 0
        assert dip_factors[0]["impact"] < 1.0

    def test_top_n_limits_results(self):
        """MEDIUM: top_n parameter limits returned factors."""
        dates = [datetime(2026, 11, 13), datetime(2026, 5, 1), datetime(2026, 7, 15)]
        factors = IndianMarketCalendar.identify_key_factors(
            dates, "mumbai", "jewelry", top_n=2
        )
        assert len(factors) <= 2

    def test_convenience_function_get_forecast_factors(self):
        """MEDIUM: Module-level convenience function works."""
        dates = [datetime(2026, 11, 13)]
        factors = get_forecast_factors(dates, "mumbai", "jewelry")
        assert isinstance(factors, list)


# ============================================================================
# G. FESTIVAL CALENDAR & CITY INSIGHTS (MEDIUM)
# ============================================================================

class TestCalendarAndInsights:
    """MEDIUM: Read-only calendar and city data accessors."""

    def test_festival_calendar_returns_all_festivals(self):
        """MEDIUM: Calendar must include all 8 major festivals."""
        calendar = IndianMarketCalendar.get_festival_calendar()
        assert len(calendar) == 8
        names = {f["name"] for f in calendar}
        assert "Diwali" in names
        assert "Holi" in names
        assert "Pongal" in names

    def test_festival_calendar_sorted_by_date(self):
        """MEDIUM: Calendar must be sorted chronologically."""
        calendar = IndianMarketCalendar.get_festival_calendar()
        dates = [f["date"] for f in calendar]
        assert dates == sorted(dates)

    def test_city_insights_mumbai(self):
        """MEDIUM: Mumbai insights must include tier, multiplier, festivals."""
        insights = IndianMarketCalendar.get_city_insights("mumbai")
        assert insights["city"] == "Mumbai"
        assert insights["tier"] == 1
        assert insights["multiplier"] == 1.3
        assert insights["festivals_observed"] > 0
        assert "peak_seasons" in insights

    def test_city_insights_unknown_city(self):
        """EDGE: Unknown city returns error dictionary."""
        insights = IndianMarketCalendar.get_city_insights("atlantis")
        assert "error" in insights

    def test_default_cities_loaded(self):
        """HIGH: Default cities include all 8 major Indian cities."""
        cities = IndianMarketCalendar._get_default_cities()
        assert len(cities) == 8
        assert "mumbai" in cities
        assert "delhi" in cities
        assert "kolkata" in cities
        assert "ahmedabad" in cities
