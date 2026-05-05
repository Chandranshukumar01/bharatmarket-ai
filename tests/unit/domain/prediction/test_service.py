"""Unit tests for Prediction Service.

Standard: 2026 Industrial (Mutation-Killing Boundary Tests + Integration)
Spec-locked: SPEC-PS1 through SPEC-PS8
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from apps.backend.domain.prediction.service import (
    _strength_from_rating,
    _coerce_peak_window,
    _estimated_window_days,
    predict_festival_sales,
)

# ============================================================================
# SECTION 1: Industrial Boundary Testing (SPEC-PS1 to SPEC-PS5)
# ============================================================================


@pytest.mark.unit
class TestPS01To05RatingBoundaries:
    """[SPEC-PS1] Rating to strength mapping boundaries."""

    @pytest.mark.parametrize(
        "rating,expected",
        [
            (None, "unknown"),  # PS01: None check
            (5, "very_high"),  # PS02: exactly 5
            (4.999, "high"),  # Boundary shift
            (4, "high"),  # PS03: exactly 4
            (3.999, "medium"),  # Boundary shift
            (3, "medium"),  # PS04: exactly 3
            (2.999, "low"),  # PS05: below medium
            (0, "low"),
            (-1, "low"),  # Negative resilience
            (1000000, "very_high"),  # Upper resilience
        ],
    )
    def test_rating_boundary_mapping_basic(self, rating, expected):
        assert _strength_from_rating(rating) == expected


@pytest.mark.unit
class TestPS06EquivalencePeakWindow:
    """[SPEC-PS2] Peak window coercion logic."""

    @pytest.mark.parametrize(
        "input_val,expected",
        [
            ([1, 5], [1, 5]),  # Valid
            (None, []),  # PS07: None handling
            ("string", []),  # PS08: Type resilience
            ({"start": 1}, []),  # Non-list
        ],
    )
    def test_coerce_peak_window(self, input_val, expected):
        assert _coerce_peak_window(input_val) == expected


@pytest.mark.unit
class TestPS07To09EstimatedWindowDays:
    """[SPEC-PS2] Window day calculation (length + abs + offset)."""

    def test_empty_window_defaults_to_7_basic(self):
        assert _estimated_window_days([]) == 7
        assert _estimated_window_days([1]) == 7

    def test_window_calculation_math(self):
        assert _estimated_window_days([1, 5]) == 5  # |5-1|+1
        assert _estimated_window_days([10, 5]) == 6  # |5-10|+1 (Commutative)
        assert _estimated_window_days([5, 5]) == 1  # Minimum 1 day


# ============================================================================
# SECTION 2: Business Logic & Orchestration (SPEC-PS6 to SPEC-PS8)
# ============================================================================


@pytest.mark.unit
class TestPredictionLogic:
    """Core prediction computation and fallback logic."""

    @pytest.mark.asyncio
    async def test_predict_returns_expected_structure(self):
        """[SPEC-PS8] Result MUST have required components."""
        with patch("backend.domain.prediction.service.get_settings") as mock_set:
            mock_set.return_value = MagicMock(enable_timegpt=False)
            with patch(
                "backend.domain.prediction.service.load_festivals",
                return_value={
                    "diwali": {
                        "regional_variations": {
                            "jaipur": {"avg_sales_uplift_percent": 200.0}
                        },
                        "business_insights": {"jewelry": {"demand_multiplier": 2.5}},
                        "commercial_rating": 5,
                    }
                },
            ):
                result = await predict_festival_sales(
                    city="jaipur",
                    festival="diwali",
                    business_type="jewelry",
                    historical_avg_daily_sales=50000.0,
                )

        assert set(result.keys()) == {
            "prediction",
            "factors",
            "comparison",
            "confidence",
            "model_used",
        }
        assert result["model_used"] == "rule_based_yaml"

    @pytest.mark.asyncio
    async def test_multiplier_clamping(self):
        """[SPEC-PS3] Demand multiplier MUST be clamped to [0.5, 2.0]."""
        mock_festivals = {
            "diwali": {
                "regional_variations": {"jaipur": {"avg_sales_uplift_percent": 100.0}},
                "business_insights": {
                    "jewelry": {"demand_multiplier": 100.0}
                },  # Extreme
                "commercial_rating": 5,
            }
        }
        # Must also patch get_settings to disable timegpt
        with patch("backend.domain.prediction.service.get_settings") as mock_set:
            mock_set.return_value = MagicMock(enable_timegpt=False)
            with patch(
                "backend.domain.prediction.service.load_festivals",
                return_value=mock_festivals,
            ):
                result = await predict_festival_sales(
                    city="jaipur",
                    festival="diwali",
                    business_type="jewelry",
                    historical_avg_daily_sales=100,
                )
                # 100% uplift * 2.0 (clamped) = 200%
                assert result["prediction"]["expected_uplift_percent"] == 200.0

    @pytest.mark.asyncio
    async def test_fallback_on_exception(self):
        """[SPEC-PS7] Any exception returns graceful fallback."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            side_effect=ValueError("Crash"),
        ):
            result = await predict_festival_sales(
                city="jaipur",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=100,
            )
            assert result["model_used"] == "fallback_error"
            assert result["confidence"] == 0.1


# ============================================================================
# SECTION 3: TimeGPT Integration
# ============================================================================


@pytest.mark.unit
class TestTimeGPTIntegration:
    """Tests for AI-driven forecasting when enabled."""

    @pytest.mark.asyncio
    async def test_timegpt_precedence(self):
        """TimeGPT should override rule-based prediction when successful."""
        mock_forecast = {"expected_uplift_percent": 280.0, "model_used": "timegpt"}

        with patch("backend.domain.prediction.service.get_settings") as mock_set:
            mock_set.return_value = MagicMock(enable_timegpt=True)
            with patch(
                "backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
                return_value=mock_forecast,
            ):
                with patch(
                    "backend.domain.prediction.service.load_festivals",
                    return_value={"diwali": {}},
                ):
                    result = await predict_festival_sales(
                        city="jaipur",
                        festival="diwali",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000.0,
                    )

        assert result["model_used"] == "timegpt"
        assert result["prediction"]["expected_uplift_percent"] == 280.0
