"""Industrial test suite for backend/domain/prediction/market_calibration.py

Spec-locked against SPEC-MC1 through SPEC-MC8.
Every test kills at least 1 cataloged mutation.
Pure logic testing. Note: MarketCalibration has a class-level dictionary but
we can patch _get_default_cities or test against the defaults.

Techniques: boundary, equivalence, invariant, metamorphic, chaos, contract.
"""

from datetime import datetime

import pytest

from apps.backend.domain.prediction.market_calibration import (
    IndianMarketCalendar,
)


# ---------------------------------------------------------------------------
# MC01 + MC02 — SPEC-MC1 — Boundary: Festival date boundaries
# Kills: M-MC1, M-MC2 (<= to < mutations at L239), SM-12 (business type removal)
# ---------------------------------------------------------------------------
class TestMC0102FestivalDateBoundaries:
    """[MC01-MC02] [SPEC-MC1] Festival impact applies exactly from start to end date inclusive."""

    def test_impact_applies_on_exact_start_date(self):
        # Diwali 2026 starts 2026-11-12
        date = datetime(2026, 11, 12)
        # Mumbai observes Diwali. Jewelry has 3.0x multiplier, Diwali impact 2.5
        # Total = 2.5 * 3.0 = 7.5 (max applies if capping later, but get_festival_impact returns total_impact=7.5)
        impact = IndianMarketCalendar.get_festival_impact(date, "mumbai", "jewelry")
        assert impact == 7.5

    def test_no_impact_day_after_end_date(self):
        # Diwali duration is 15. End = 2026-11-12 + 15 = 2026-11-27
        # Day after end = 2026-11-28
        date = datetime(2026, 11, 28)
        impact = IndianMarketCalendar.get_festival_impact(date, "mumbai", "jewelry")
        assert impact == 1.0


# ---------------------------------------------------------------------------
# MC03 — SPEC-MC2 — Invariant: Total multiplier capped at 5.0
# Kills: M-MC7 (cap removal at L364)
# ---------------------------------------------------------------------------
class TestMC03MultiplierCap:
    """[MC03] [SPEC-MC2] Total multiplier in calibrate_forecast MUST be capped at 5.0."""

    def test_total_multiplier_capped(self):
        # Behavioral testing: Simulate a massive historical outlier conceptually by updating data configs,
        # forcing the real get_festival_impact logic to execute and naturally exceed 5.0, proving the cap.
        original_seasonality = IndianMarketCalendar.BUSINESS_SEASONALITY.get(
            "jewelry", {}
        ).copy()
        try:
            IndianMarketCalendar.BUSINESS_SEASONALITY["jewelry"]["diwali"] = (
                15.0  # Force > 5.0
            )

            base_forecast = [100.0]
            dates = [datetime(2026, 11, 12)]

            calibrated, factors = IndianMarketCalendar.calibrate_forecast(
                base_forecast, dates, "mumbai", "jewelry"
            )
            # Must be capped exactly at 500 (100 * 5.0)
            assert calibrated[0] == 500.0
            assert factors[0]["total_multiplier"] == 5.0
        finally:
            IndianMarketCalendar.BUSINESS_SEASONALITY["jewelry"] = original_seasonality


# ---------------------------------------------------------------------------
# MC04 — SPEC-MC8 — Invariant: Calibrated values never negative
# Kills: subtraction mutation (XM-05)
# ---------------------------------------------------------------------------
class TestMC04NeverNegative:
    """[MC04] [SPEC-MC8] Calibrated values MUST NEVER be negative."""

    def test_calibrated_values_never_negative(self):
        # Pass extremely negative base forecasts into the full end-to-end function
        # to ensure the business rule strictly bounds output to >= 0 at the end of the pipeline.
        base_forecast = [-100.0, -500.0, -0.01]
        dates = [datetime(2026, 1, 1), datetime(2026, 11, 12), datetime(2026, 12, 1)]

        calibrated, _ = IndianMarketCalendar.calibrate_forecast(
            base_forecast, dates, "mumbai", "jewelry"
        )

        for val in calibrated:
            assert val >= 0.0


# ---------------------------------------------------------------------------
# MC05 + MC06 + MC07 + MC08 — SPEC-MC3 — Boundary: Payday cycles
# Kills: M-MC3 (day list), M-MC4 (constant swap), M-MC5 (>= to >), SM-03 (payday negation)
# ---------------------------------------------------------------------------
class TestMC05To08PaydayBoundaries:
    """[MC05-MC08] [SPEC-MC3] Payday multiplier boundaries."""

    @pytest.mark.parametrize(
        "day, expected",
        [
            (1, 1.25),  # MC05: Exact payday
            (2, 1.25),  # MC06: Grace period
            (14, 1.10),  # Pre-mid payday
            (15, 1.20),  # MC07: Mid-month payday (not 1.25)
            (16, 1.10),  # Post-mid
            (25, 0.90),  # M-MC6: Pre-month-end dip
            (28, 0.85),  # MC08: Month-end dip
            (31, 0.85),  # End over 28
            (10, 1.0),  # Neutral
        ],
    )
    def test_payday_multiplier_boundaries(self, day, expected):
        date = datetime(2026, 1, day)
        assert IndianMarketCalendar.get_payday_boost(date) == expected


# ---------------------------------------------------------------------------
# MC10 + MC11 + MC12 — SPEC-MC4, SPEC-MC5, SPEC-MC6 — Equivalence: Weather and Unknown
# Kills: monsoon removal, wedding removal, unknown city crash (SM-04 city swap)
# ---------------------------------------------------------------------------
class TestMC10To12WeatherAndUnknown:
    """[MC10-MC12] [SPEC-MC4,5,6] Weather impacts and unknown city handling."""

    def test_monsoon_dip_mumbai_july(self):
        # July (7) in Mumbai
        date = datetime(2026, 7, 15)
        assert IndianMarketCalendar.get_weather_impact(date, "mumbai") == 0.90
        # Not in Delhi
        assert IndianMarketCalendar.get_weather_impact(date, "delhi") == 1.0

    def test_wedding_boost_delhi_nov(self):
        # Nov (11) in Delhi
        date = datetime(2026, 11, 15)
        assert IndianMarketCalendar.get_weather_impact(date, "delhi") == 1.15
        # Not in Mumbai
        assert IndianMarketCalendar.get_weather_impact(date, "mumbai") == 1.0

    def test_unknown_city_returns_1(self):
        date = datetime(2026, 7, 15)
        assert IndianMarketCalendar.get_weather_impact(date, "atlantis") == 1.0
        assert IndianMarketCalendar.get_festival_impact(date, "atlantis", "food") == 1.0
        assert IndianMarketCalendar.get_city_multiplier("atlantis") == 1.0


# ---------------------------------------------------------------------------
# MC13 — SPEC-MC7 — Metamorphic: Case insensitivity
# Kills: M-MC8 (lower removal)
# ---------------------------------------------------------------------------
class TestMC13CaseInsensitivity:
    """[MC13] [SPEC-MC7] City lookup MUST be case-insensitive."""

    def test_city_string_case_ignored(self):
        date = datetime(2026, 11, 12)
        upper = IndianMarketCalendar.get_festival_impact(date, "MUMBAI", "JEWELRY")
        lower = IndianMarketCalendar.get_festival_impact(date, "mumbai", "jewelry")
        assert upper == lower
        assert upper > 1.0  # Verify it actually matched


# ---------------------------------------------------------------------------
# MC14 — SPEC-MC8 (Resilience) — Chaos: Empty inputs
# Kills: Empty list crash
# ---------------------------------------------------------------------------
class TestMC14EmptyInputs:
    """[MC14] [SPEC-MC8] Empty base_forecast and dates MUST return empty tuples."""

    def test_empty_lists_return_cleanly(self):
        calibrated, factors = IndianMarketCalendar.calibrate_forecast(
            [], [], "mumbai", "jewelry"
        )
        assert calibrated == []
        assert factors == []


# ---------------------------------------------------------------------------
# SPEC COMPLIANCE
# ---------------------------------------------------------------------------
class TestSpecComplianceMarketCalibration:
    """[SPEC] Validate SPEC-MC1 through SPEC-MC8 business rules."""

    def test_spec_mc1_festival_period_inclusive(self):
        """[SPEC-MC1] Festival applies start to end date inclusive."""
        # Diwali is 2026-11-12, duration 15. End = 27th
        assert (
            IndianMarketCalendar.get_festival_impact(
                datetime(2026, 11, 12), "mumbai", "jewelry"
            )
            > 1.0
        )
        assert (
            IndianMarketCalendar.get_festival_impact(
                datetime(2026, 11, 27), "mumbai", "jewelry"
            )
            > 1.0
        )
        assert (
            IndianMarketCalendar.get_festival_impact(
                datetime(2026, 11, 28), "mumbai", "jewelry"
            )
            == 1.0
        )

    def test_spec_mc3_payday_rules_exact(self):
        """[SPEC-MC3] All exact payday rules applied."""
        boosts = {
            1: 1.25,
            2: 1.25,
            14: 1.10,
            15: 1.20,
            16: 1.10,
            25: 0.90,
            27: 0.90,
            28: 0.85,
            31: 0.85,
        }
        for day, expected in boosts.items():
            assert (
                IndianMarketCalendar.get_payday_boost(datetime(2026, 1, day))
                == expected
            )

    def test_spec_mc4_monsoon_dip_cities(self):
        """[SPEC-MC4] Monsoon applies only to specific cities target."""
        date = datetime(2026, 7, 15)
        assert IndianMarketCalendar.get_weather_impact(date, "mumbai") == 0.90
        assert IndianMarketCalendar.get_weather_impact(date, "delhi") == 1.0

    def test_spec_mc5_wedding_boost_cities(self):
        """[SPEC-MC5] Wedding boost applies only to specific North cities."""
        date = datetime(2026, 11, 15)
        assert IndianMarketCalendar.get_weather_impact(date, "delhi") == 1.15
        assert IndianMarketCalendar.get_weather_impact(date, "mumbai") == 1.0
