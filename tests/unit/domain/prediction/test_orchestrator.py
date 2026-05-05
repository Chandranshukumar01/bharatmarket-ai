"""Unit tests for Prediction Orchestrator.

Tests business logic in backend.domain.prediction.orchestrator:
- Input validation (city, festival, business_type)
- Prediction workflow orchestration
- Analytics recording
- Result persistence
"""

from unittest.mock import AsyncMock, patch

import pytest

from apps.backend.domain.prediction.orchestrator import (
    PredictionServiceError,
    PredictionValidationError,
    orchestrate_festival_prediction,
)


@pytest.mark.unit
@pytest.mark.asyncio
class TestOrchestrationWorkflow:
    """Tests for the primary orchestrate_festival_prediction function."""

    async def test_orchestrate_festival_prediction_success(self):
        """Should orchestrate complete prediction workflow successfully."""
        mock_prediction = {
            "prediction": {"expected_uplift_percent": 2.5, "factors": ["diwali"]},
            "confidence": 0.85,
        }

        with patch(
            "backend.domain.prediction.orchestrator.prediction_service.predict_festival_sales",
            new_callable=AsyncMock,
            return_value=mock_prediction,
        ):
            with patch(
                "backend.domain.prediction.orchestrator.analytics_store.record_prediction"
            ) as mock_analytics:
                with patch(
                    "backend.domain.prediction.orchestrator.persistence.save_prediction_run"
                ) as mock_persist:
                    result = await orchestrate_festival_prediction(
                        city="jaipur",
                        festival="diwali_2024",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000,
                    )

        assert result is not None
        assert result.get("prediction") is not None
        mock_analytics.assert_called_once()
        mock_persist.assert_called_once()

    async def test_orchestrate_festival_prediction_service_failure(self):
        """Should handle prediction service failure and raise PredictionServiceError."""
        with patch(
            "backend.domain.prediction.orchestrator.prediction_service.predict_festival_sales",
            new_callable=AsyncMock,
            side_effect=Exception("Model crashed"),
        ):
            with pytest.raises(PredictionServiceError):
                await orchestrate_festival_prediction(
                    city="jaipur",
                    festival="diwali_2024",
                    business_type="jewelry",
                    historical_avg_daily_sales=50000,
                )


@pytest.mark.unit
@pytest.mark.asyncio
class TestInputValidation:
    """Tests for business rule validation at the orchestrator layer."""

    async def test_orchestrate_festival_prediction_validation_failure(self):
        """Should raise validation error for empty city."""
        with pytest.raises(PredictionValidationError):
            await orchestrate_festival_prediction(
                city="",
                festival="diwali_2024",
                business_type="jewelry",
                historical_avg_daily_sales=50000,
            )

    async def test_orchestrate_festival_prediction_negative_sales(self):
        """Should raise validation error for negative sales (if enforced at domain layer)."""
        # Note: If Pydantic handles this at API layer, domain layer may also enforce it for safety.
        with pytest.raises(PredictionValidationError):
            await orchestrate_festival_prediction(
                city="jaipur",
                festival="diwali_2024",
                business_type="jewelry",
                historical_avg_daily_sales=-1000,
            )


@pytest.mark.unit
@pytest.mark.asyncio
class TestSideEffects:
    """Tests for analytics and persistence side effects."""

    async def test_orchestrate_records_analytics_even_on_persistence_failure(self):
        """Analytics should be recorded even if persistence fails (non-blocking)."""
        mock_prediction = {
            "prediction": {"expected_uplift_percent": 2.5},
            "confidence": 0.85,
        }

        with patch(
            "backend.domain.prediction.orchestrator.prediction_service.predict_festival_sales",
            new_callable=AsyncMock,
            return_value=mock_prediction,
        ):
            with patch(
                "backend.domain.prediction.orchestrator.analytics_store.record_prediction"
            ) as mock_record:
                with patch(
                    "backend.domain.prediction.orchestrator.persistence.save_prediction_run",
                    new_callable=AsyncMock,
                    side_effect=Exception("DB Down"),
                ):
                    result = await orchestrate_festival_prediction(
                        city="jaipur",
                        festival="diwali_2024",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000,
                    )

        assert result is not None
        mock_record.assert_called_once()
