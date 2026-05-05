"""Tests for prediction error handling.

BEHAVIOR: Fallback responses for various error conditions
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import patch

import pytest


class TestInputValidation:
    """Input validation and type coercion."""

    @pytest.mark.asyncio
    async def test_non_string_city_converted_to_string(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_042
        Non-string city is converted to string."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city=123,  # Non-string
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert "prediction" in result

    @pytest.mark.asyncio
    async def test_invalid_sales_value_handled(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_043
        Invalid historical_avg_daily_sales is handled."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales="invalid",
            )

            # Should not raise, returns fallback
            assert "prediction" in result


class TestFallbackResponses:
    """Fallback responses for failures."""

    @pytest.mark.asyncio
    async def test_exception_returns_fallback_error_model(self):
        """BEHAVIOR_ID: PRED_044
        Unhandled exception returns fallback_error model."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with patch(
            "apps.backend.domain.prediction.service.load_festivals",
            side_effect=Exception("Unexpected error"),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["model_used"] == "fallback_error"
            assert result["prediction"]["confidence"] == 0.1
            assert result["prediction"]["expected_uplift_percent"] == 0.0

    @pytest.mark.asyncio
    async def test_fallback_has_valid_structure(self):
        """BEHAVIOR_ID: PRED_045
        Fallback response has valid structure."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with patch(
            "apps.backend.domain.prediction.service.load_festivals", side_effect=Exception("Test")
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert "prediction" in result
            assert "factors" in result
            assert "comparison" in result
            assert "confidence" in result
            assert "model_used" in result
