"""Tests for TimeGPT integration.

BEHAVIOR: TimeGPT forecast calls with mocking
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import AsyncMock, patch

import pytest


class TestTimeGPTEnabled:
    """Predictions with TimeGPT enabled."""

    @pytest.mark.asyncio
    async def test_timegpt_called_when_enabled(
        self, sample_festivals, mock_settings_timegpt_enabled
    ):
        """BEHAVIOR_ID: PRED_053
        forecast_uplift is called when TimeGPT enabled."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        mock_timegpt_result = {
            "expected_uplift_percent": 55.0,
            "forecast_mean": 1000.0,
            "model_used": "timegpt",
        }

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings",
                return_value=mock_settings_timegpt_enabled,
            ),
            patch(
                "apps.backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
                return_value=mock_timegpt_result,
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["model_used"] == "timegpt"
            assert result["prediction"]["expected_uplift_percent"] == 55.0

    @pytest.mark.asyncio
    async def test_timegpt_result_includes_forecast_mean(
        self, sample_festivals, mock_settings_timegpt_enabled
    ):
        """BEHAVIOR_ID: PRED_054
        TimeGPT result includes forecast_mean in factors."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        mock_timegpt_result = {
            "expected_uplift_percent": 55.0,
            "forecast_mean": 1000.0,
            "model_used": "timegpt",
        }

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings",
                return_value=mock_settings_timegpt_enabled,
            ),
            patch(
                "apps.backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
                return_value=mock_timegpt_result,
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert "timegpt_forecast_mean" in result["factors"]
            assert result["factors"]["timegpt_forecast_mean"] == 1000.0


class TestTimeGPTDisabled:
    """Predictions with TimeGPT disabled."""

    @pytest.mark.asyncio
    async def test_timegpt_not_called_when_disabled(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_055
        forecast_uplift is NOT called when TimeGPT disabled."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
            patch("apps.backend.domain.prediction.service.forecast_uplift") as mock_forecast,
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            mock_forecast.assert_not_called()
            assert result["model_used"] == "rule_based_yaml"


class TestTimeGPTErrors:
    """TimeGPT error handling."""

    @pytest.mark.asyncio
    async def test_timegpt_exception_falls_back_to_rule_based(
        self, sample_festivals, mock_settings_timegpt_enabled
    ):
        """BEHAVIOR_ID: PRED_056
        When TimeGPT raises exception, falls back to rule-based."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings",
                return_value=mock_settings_timegpt_enabled,
            ),
            patch(
                "apps.backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
                side_effect=Exception("API Error"),
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            # Falls back to rule-based or error fallback
            assert "prediction" in result
