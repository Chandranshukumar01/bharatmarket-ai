"""Industrial test suite for backend/domain/prediction/service.py

Focus: Integration/invariant tests not covered by domain/prediction/test_service.py.
Every test kills at least 1 cataloged mutation.

Removed (covered by domain/prediction/test_service.py):
  - TestPS01StrengthFromNone
  - TestPS02To05RatingBoundaries
  - TestPS07To09EstimatedWindowDays (window math)
  - TestSpecCompliancePredictionService.test_spec_ps1_all_rating_categories
  - TestSpecCompliancePredictionService.test_spec_ps2_peak_window_default
"""

from unittest.mock import MagicMock, patch

import pytest

from backend.domain.prediction.service import (
    _coerce_peak_window,
    predict_festival_sales,
)

MOCK_FESTIVALS = {
    "diwali": {
        "commercial_rating": 5,
        "regional_variations": {
            "mumbai": {
                "avg_sales_uplift_percent": 150.0,
                "top_categories": ["electronics"],
                "peak_shopping_window": [1, 5],
            }
        },
        "business_insights": {
            "electronics": {
                "demand_multiplier": 1.5,
                "key_products": ["phones"],
                "messaging_angle": "gifts",
            }
        },
    }
}


class MockSettings:
    enable_timegpt = False


# ---------------------------------------------------------------------------
# PS06 — SPEC-PS2 — Equivalence: invalid peak window
# Kills: type guard removal
# NOTE: valid list + object identity tested in edge_cases file
# ---------------------------------------------------------------------------
class TestPS06CoercePeakWindow:
    """[PS06] [SPEC-PS2] Non-list peak window MUST coerce to empty list."""

    @pytest.mark.parametrize(
        "invalid_input",
        [None, "1, 5", {"start": 1, "end": 5}, 15],
    )
    def test_invalid_peak_window_coerced(self, invalid_input):
        assert _coerce_peak_window(invalid_input) == []


# ---------------------------------------------------------------------------
# PS10 — SPEC-PS3 — Invariant: demand multiplier clamped
# Kills: M-PS6 (clamp removal at L106)
# ---------------------------------------------------------------------------
class TestPS10MultiplierClamped:
    """[PS10] [SPEC-PS3] Demand multiplier ALWAYS clamped to [0.5, 2.0]."""

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_multiplier_clamped_high(self, mock_load, mock_settings):
        mock_data = {k: v for k, v in MOCK_FESTIVALS.items()}
        mock_data["diwali"]["business_insights"]["electronics"]["demand_multiplier"] = (
            100.0
        )
        mock_load.return_value = mock_data
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        assert result["factors"]["demand_multiplier"] == 100.0  # raw preserved
        assert (
            result["prediction"]["expected_uplift_percent"] == 300.0
        )  # 150 * clamp(2.0)

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_multiplier_clamped_low(self, mock_load, mock_settings):
        mock_data = {k: v for k, v in MOCK_FESTIVALS.items()}
        mock_data["diwali"]["business_insights"]["electronics"]["demand_multiplier"] = (
            0.1
        )
        mock_load.return_value = mock_data
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        assert result["factors"]["demand_multiplier"] == 0.1  # raw preserved
        assert (
            result["prediction"]["expected_uplift_percent"] == 75.0
        )  # 150 * clamp(0.5)


# ---------------------------------------------------------------------------
# PS11 — SPEC-PS4 — Invariant: confidence bounds
# Kills: M-PS7 (cap removal)
# ---------------------------------------------------------------------------
class TestPS11ConfidenceBounds:
    """[PS11] [SPEC-PS4] Confidence is bounded in [0.1, 0.95]."""

    @patch("backend.domain.prediction.service.get_settings")
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_confidence_never_exceeds_95(self, mock_load, mock_settings):
        mock_load.return_value = MOCK_FESTIVALS
        mock_set = MagicMock()
        mock_set.enable_timegpt = True
        mock_settings.return_value = mock_set
        with patch("backend.domain.prediction.service.forecast_uplift") as mock_timegpt:
            mock_timegpt.return_value = {
                "expected_uplift_percent": 200.0,
                "model_used": "timegpt",
            }
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="electronics",
                historical_avg_daily_sales=100,
            )
        assert 0.1 <= result["confidence"] <= 0.95
        assert 0.1 <= result["prediction"]["confidence"] <= 0.95


# ---------------------------------------------------------------------------
# PS12 — SPEC-PS5 — Invariant: revenue relation
# ---------------------------------------------------------------------------
class TestPS12RevenueRelation:
    """[PS12] [SPEC-PS5] festival_period >= normal_period when uplift >= 0."""

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_revenue_monotonically_increases_with_positive_uplift(
        self, mock_load, mock_get_settings
    ):
        mock_load.return_value = MOCK_FESTIVALS
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=1000,
        )
        pred = result["prediction"]
        assert pred["expected_uplift_percent"] >= 0
        assert (
            pred["expected_revenue"]["festival_period"]
            >= pred["expected_revenue"]["normal_period"]
        )


# ---------------------------------------------------------------------------
# PS13 — SPEC-PS8 — Contract: output keys
# ---------------------------------------------------------------------------
class TestPS13OutputContract:
    """[PS13] [SPEC-PS8] Output MUST have exactly 5 top-level keys."""

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_output_has_exact_keys(self, mock_load, mock_get_settings):
        mock_load.return_value = MOCK_FESTIVALS
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        assert set(result.keys()) == {
            "prediction",
            "factors",
            "comparison",
            "confidence",
            "model_used",
        }


# ---------------------------------------------------------------------------
# PS14 — SPEC-PS7 — Contract: exception fallback (detailed)
# ---------------------------------------------------------------------------
class TestPS14ExceptionFallback:
    """[PS14] [SPEC-PS7] ANY exception returns specific fallback dict."""

    @patch("backend.domain.prediction.service.get_settings")
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_fallback_on_exception(self, mock_load, mock_settings):
        mock_load.side_effect = ValueError("Corrupted YAML")
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        assert result["model_used"] == "fallback_error"
        assert result["confidence"] == 0.1
        assert result["prediction"]["expected_revenue"]["festival_period"] == 0
        assert set(result["factors"].keys()) == set()


# ---------------------------------------------------------------------------
# SPEC COMPLIANCE — unique tests only
# ---------------------------------------------------------------------------
class TestSpecCompliancePredictionService:
    """[SPEC] Unique SPEC compliance tests."""

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_spec_ps6_non_numeric_sales_coerced(
        self, mock_load, mock_get_settings
    ):
        """[SPEC-PS6] Non-numeric historical_avg_daily_sales coerced to 0.0."""
        mock_load.return_value = MOCK_FESTIVALS
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales="invalid",
        )
        assert result["prediction"]["expected_revenue"]["normal_period"] == 0.0
