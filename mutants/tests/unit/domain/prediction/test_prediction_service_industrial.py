"""Industrial test suite for backend/domain/prediction/service.py

Spec-locked against SPEC-PS1 through SPEC-PS8.
Every test kills at least 1 cataloged mutation.
Uses load_festivals() and get_settings() mocks ONLY — no pure logic mocking.

Techniques: boundary, equivalence, invariant, metamorphic, contract, fuzz.
"""

from unittest.mock import MagicMock, patch

import pytest

from backend.domain.prediction.service import (
    _coerce_peak_window,
    _estimated_window_days,
    _strength_from_rating,
    predict_festival_sales,
)


# ---------------------------------------------------------------------------
# MOCK DATA
# ---------------------------------------------------------------------------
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
# PS01 — SPEC-PS1 — Boundary: None rating
# Kills: None check removal at L11
# ---------------------------------------------------------------------------
class TestPS01StrengthFromNone:
    """[PS01] [SPEC-PS1] Rating None MUST return 'unknown'."""

    def test_none_rating_is_unknown(self):
        assert _strength_from_rating(None) == "unknown"


# ---------------------------------------------------------------------------
# PS02 + PS03 + PS04 + PS05 — SPEC-PS1 — Boundary: rating thresholds
# Kills: M-PS1, M-PS2, M-PS3 (>= to > mutations), boundary shift
# SM-01 (strength swap)
# ---------------------------------------------------------------------------
class TestPS02To05RatingBoundaries:
    """[PS02-05] [SPEC-PS1] Exact boundaries for rating mapping."""

    @pytest.mark.parametrize(
        "rating, expected_strength",
        [
            (5, "very_high"),  # PS02: exactly 5
            (4.999, "high"),  # Boundary shift
            (4, "high"),  # PS03: exactly 4
            (3, "medium"),  # PS04: exactly 3
            (2.999, "low"),  # PS05: below medium
            (0, "low"),
            (-1, "low"),
        ],
    )
    def test_rating_boundaries(self, rating, expected_strength):
        assert _strength_from_rating(rating) == expected_strength


# ---------------------------------------------------------------------------
# PS06 — SPEC-PS2 — Equivalence: invalid peak window
# Kills: type guard removal
# ---------------------------------------------------------------------------
class TestPS06CoercePeakWindow:
    """[PS06] [SPEC-PS2] Non-list peak window MUST coerce to empty list."""

    @pytest.mark.parametrize(
        "invalid_input",
        [
            None,
            "1, 5",
            {"start": 1, "end": 5},
            15,
        ],
    )
    def test_invalid_peak_window_coerced(self, invalid_input):
        assert _coerce_peak_window(invalid_input) == []

    def test_valid_list_preserved(self):
        assert _coerce_peak_window([1, 5]) == [1, 5]


# ---------------------------------------------------------------------------
# PS07 + PS08 + PS09 — SPEC-PS2 — Boundary: window day calculation
# Kills: length guard removal, M-PS4 (abs removal), M-PS5 (+1 removal)
# ---------------------------------------------------------------------------
class TestPS07To09EstimatedWindowDays:
    """[PS07-09] [SPEC-PS2] Peak window days calculation."""

    def test_empty_window_defaults_to_7(self):
        # PS07: length guard removal
        assert _estimated_window_days([]) == 7
        assert _estimated_window_days([1]) == 7

    def test_reversed_window_uses_abs(self):
        # PS08: M-PS4 abs() removal
        assert _estimated_window_days([10, 5]) == 6  # abs(5-10)+1

    def test_same_day_window_returns_1(self):
        # PS09: M-PS5 +1 removal
        assert _estimated_window_days([5, 5]) == 1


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
        """Test that multipliers > 2.0 are clamped to 2.0 for prediction calculation."""
        mock_data_high = MOCK_FESTIVALS.copy()
        mock_data_high["diwali"]["business_insights"]["electronics"][
            "demand_multiplier"
        ] = 100.0
        mock_load.return_value = mock_data_high

        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        # Raw multiplier is preserved in factors
        assert result["factors"]["demand_multiplier"] == 100.0
        # But prediction is clamped: 150 * 2.0 = 300
        assert result["prediction"]["expected_uplift_percent"] == 300.0
        assert result["prediction"]["confidence"] >= 0.1

    @patch(
        "backend.domain.prediction.service.get_settings", return_value=MockSettings()
    )
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_multiplier_clamped_low(self, mock_load, mock_settings):
        """Test that multipliers < 0.5 are clamped to 0.5 for prediction calculation."""
        mock_data_low = MOCK_FESTIVALS.copy()
        mock_data_low["diwali"]["business_insights"]["electronics"][
            "demand_multiplier"
        ] = 0.1
        mock_load.return_value = mock_data_low

        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali",
            business_type="electronics",
            historical_avg_daily_sales=100,
        )
        # Raw multiplier is preserved in factors
        assert result["factors"]["demand_multiplier"] == 0.1
        # But prediction is clamped: 150 * 0.5 = 75
        assert result["prediction"]["expected_uplift_percent"] == 75.0


# ---------------------------------------------------------------------------
# PS11 — SPEC-PS4 — Invariant: confidence bounds
# Kills: M-PS7 (cap removal), SM-11 (additive confidence bounds)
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
            # TimeGPT boosts confidence heavily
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
# Kills: revenue formula mutation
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
        prediction = result["prediction"]
        assert prediction["expected_uplift_percent"] >= 0
        expected_revenue = prediction["expected_revenue"]
        assert expected_revenue["festival_period"] >= expected_revenue["normal_period"]


# ---------------------------------------------------------------------------
# PS13 — SPEC-PS8 — Contract: output keys
# Kills: key removal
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
# PS14 — SPEC-PS7 — Contract: exception fallback
# Kills: M-PS8 (coercion removal), SM-02 (empty fallback), fallback label mutation
# ---------------------------------------------------------------------------
class TestPS14ExceptionFallback:
    """[PS14] [SPEC-PS7] ANY exception returns specific fallback dict."""

    @patch("backend.domain.prediction.service.get_settings")
    @patch("backend.domain.prediction.service.load_festivals")
    @pytest.mark.anyio
    async def test_fallback_on_exception(self, mock_load, mock_settings):
        # Force an exception (e.g., mock_load throws ValueError)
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
# SPEC COMPLIANCE
# ---------------------------------------------------------------------------
class TestSpecCompliancePredictionService:
    """[SPEC] Validate SPEC-PS1 through SPEC-PS8 business rules."""

    def test_spec_ps1_all_rating_categories(self):
        """[SPEC-PS1] All rating categories match logic."""
        assert _strength_from_rating(5) == "very_high"
        assert _strength_from_rating(4) == "high"
        assert _strength_from_rating(3) == "medium"
        assert _strength_from_rating(1) == "low"
        assert _strength_from_rating(None) == "unknown"

    def test_spec_ps2_peak_window_default(self):
        """[SPEC-PS2] Empty peak window defaults to 7 days."""
        assert _estimated_window_days([]) == 7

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
