"""Tests for PredictionService wrapper class.

BEHAVIOR: Service wrapper delegates to predict_festival_sales
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import patch

import pytest


class TestPredictionServiceWrapper:
    """PredictionService wraps predict_festival_sales."""

    @pytest.mark.asyncio
    async def test_service_predict_delegates_to_function(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_046
        Service.predict() calls predict_festival_sales."""
        from apps.backend.domain.prediction.service import PredictionService

        service = PredictionService()

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await service.predict(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert "prediction" in result
            assert "confidence" in result

    @pytest.mark.asyncio
    async def test_service_accepts_historical_series(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_047
        Service accepts optional historical_series parameter."""
        from apps.backend.domain.prediction.service import PredictionService

        service = PredictionService()

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await service.predict(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
                historical_series=[100, 200, 300],
            )

            assert "prediction" in result
