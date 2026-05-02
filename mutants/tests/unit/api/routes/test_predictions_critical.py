"""P0 Critical: Prediction API Business Logic Tests

Failure modes:
- Invalid input → 500 error (should be 400)
- Orchestrator failure → no fallback
- Cache miss storm → DB overload
- Missing validation → bad data in system
"""

import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import FastAPI


# Create test app with isolated prediction routes
@pytest.fixture
def prediction_client():
    """Create test client with prediction routes only."""
    from backend.api.routes.predictions import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1/predictions")
    return TestClient(app)


@pytest.mark.unit
class TestPredictionRoutesCritical:
    """Test prediction API routes with edge cases."""

    @pytest.mark.unit
    def test_predict_festival_sales_success(self, prediction_client):
        """P0: Should return prediction for valid request."""

        mock_result = {
            "prediction": {"uplift": 2.5, "confidence": 0.85},
            "factors": {"festival": "diwali", "city": "jaipur"},
            "comparison": {"vs_last_year": 1.3},
            "confidence": 0.85,
            "model_used": "ensemble",
            "city": "jaipur",
        }

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            response = prediction_client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "historical_avg_daily_sales": 50000,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "prediction" in data
        assert data["confidence"] == 0.85

    @pytest.mark.unit
    def test_predict_festival_sales_validation_error(self, prediction_client):
        """P0: Should return 400 for validation errors.

        Tests line 94-95 - proper error handling.
        """
        from backend.domain.prediction.orchestrator import PredictionValidationError

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            side_effect=PredictionValidationError("Invalid city"),
        ):
            response = prediction_client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "invalid_city",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "historical_avg_daily_sales": 50000,
                },
            )

        assert response.status_code == 400
        assert "Invalid city" in response.json()["detail"]

    @pytest.mark.unit
    def test_predict_festival_sales_service_error(self, prediction_client):
        """P0: Should return 500 for service errors.

        Tests line 97-98 - proper error handling.
        """
        from backend.domain.prediction.orchestrator import PredictionServiceError

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            side_effect=PredictionServiceError("Model failure"),
        ):
            response = prediction_client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "historical_avg_daily_sales": 50000,
                },
            )

        assert response.status_code == 500
        assert "Model failure" in response.json()["detail"]

    @pytest.mark.unit
    def test_predict_festival_sales_missing_required_fields(self, prediction_client):
        """P0: Should reject requests with missing required fields."""
        response = prediction_client.post(
            "/api/v1/predictions/festival",
            json={
                "city": "jaipur"
                # Missing: business_type, festival, historical_avg_daily_sales
            },
        )

        assert response.status_code == 422  # FastAPI validation error

    @pytest.mark.unit
    def test_predict_festival_sales_invalid_sales_value(self, prediction_client):
        """P0: Should reject negative or zero sales values."""
        response = prediction_client.post(
            "/api/v1/predictions/festival",
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "historical_avg_daily_sales": 0,  # Invalid: must be > 0
            },
        )

        assert response.status_code == 422

    @pytest.mark.unit
    def test_predict_festival_sales_excessive_sales_value(self, prediction_client):
        """P0: Should reject unrealistically high sales values (sanity check)."""
        response = prediction_client.post(
            "/api/v1/predictions/festival",
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "historical_avg_daily_sales": 10_000_000_000,  # Exceeds 1B limit
            },
        )

        assert response.status_code == 422

    @pytest.mark.unit
    def test_get_upcoming_festivals_success(self, prediction_client):
        """P0: Should return festivals for valid city."""
        mock_festivals = [
            {"name": "Diwali", "date": "2024-11-01", "significance": "high"},
            {"name": "Dhanteras", "date": "2024-10-29", "significance": "high"},
        ]

        with patch(
            "backend.api.routes.predictions.get_upcoming_festivals_for_city",
            return_value=mock_festivals,
        ):
            response = prediction_client.get(
                "/api/v1/predictions/festivals/jaipur?limit=5"
            )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["name"] == "Diwali"

    @pytest.mark.unit
    def test_get_upcoming_festivals_validation_error(self, prediction_client):
        """P0: Should handle validation errors for festivals endpoint."""
        from backend.domain.prediction.orchestrator import PredictionValidationError

        with patch(
            "backend.api.routes.predictions.get_upcoming_festivals_for_city",
            side_effect=PredictionValidationError("Invalid city"),
        ):
            response = prediction_client.get(
                "/api/v1/predictions/festivals/invalid_city"
            )

        assert response.status_code == 400

    @pytest.mark.unit
    def test_get_upcoming_festivals_default_limit(self, prediction_client):
        """P1: Should use default limit of 5 when not specified."""
        with patch(
            "backend.api.routes.predictions.get_upcoming_festivals_for_city"
        ) as mock_get:
            mock_get.return_value = []

            prediction_client.get("/api/v1/predictions/festivals/jaipur")

            # Verify default limit was used
            mock_get.assert_called_once_with("jaipur", 5)

    @pytest.mark.unit
    def test_batch_predict_success(self, prediction_client):
        """P0: Should handle batch predictions for multiple cities."""
        mock_results = {
            "predictions": [
                {"city": "jaipur", "uplift": 2.5},
                {"city": "delhi", "uplift": 1.8},
            ],
            "festival": "diwali_2024",
        }

        with patch(
            "backend.api.routes.predictions.batch_predict_festivals",
            new_callable=AsyncMock,
            return_value=mock_results,
        ):
            response = prediction_client.post(
                "/api/v1/predictions/batch-predict",
                json={"cities": ["jaipur", "delhi"], "festival": "diwali_2024"},
            )

        assert response.status_code == 200
        data = response.json()
        assert len(data["predictions"]) == 2

    @pytest.mark.unit
    def test_batch_predict_empty_cities(self, prediction_client):
        """P0: Should handle empty cities list (may accept or reject)."""
        response = prediction_client.post(
            "/api/v1/predictions/batch-predict",
            json={"cities": [], "festival": "diwali_2024"},
        )

        # API may accept (200) or reject (422) - both are valid behaviors
        assert response.status_code in [200, 422]

    @pytest.mark.unit
    def test_batch_predict_validation_error(self, prediction_client):
        """P0: Should return 400 for batch validation errors."""
        from backend.domain.prediction.orchestrator import PredictionValidationError

        with patch(
            "backend.api.routes.predictions.batch_predict_festivals",
            new_callable=AsyncMock,
            side_effect=PredictionValidationError("Invalid festival"),
        ):
            response = prediction_client.post(
                "/api/v1/predictions/batch-predict",
                json={"cities": ["jaipur"], "festival": "invalid_festival"},
            )

        assert response.status_code == 400


@pytest.mark.unit
class TestPredictionOrchestratorCritical:
    """Test prediction orchestrator business logic."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_success(self):
        """P0: Should orchestrate complete prediction workflow."""
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
        )

        # Mock prediction result with proper structure for analytics recording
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

        # Verify result has expected structure
        assert result is not None
        assert result.get("prediction") is not None
        # Analytics and persistence called
        mock_analytics.assert_called_once()
        mock_persist.assert_called_once()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_validation_failure(self):
        """P0: Should raise validation error for invalid inputs."""
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
            PredictionValidationError,
        )

        with pytest.raises(PredictionValidationError):
            await orchestrate_festival_prediction(
                city="",  # Invalid: empty city
                festival="diwali_2024",
                business_type="jewelry",
                historical_avg_daily_sales=50000,
            )

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_service_failure(self):
        """P0: Should handle prediction service failure gracefully."""
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
            PredictionServiceError,
        )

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
    async def test_orchestrate_records_analytics(self):
        """P1: Should record analytics after successful prediction."""
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
        )

        # Mock prediction result with proper structure for analytics
        mock_prediction = {
            "prediction": {"expected_uplift_percent": 2.5, "factors": []},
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
                    "backend.domain.prediction.orchestrator.persistence.save_prediction_run"
                ):
                    result = await orchestrate_festival_prediction(
                        city="jaipur",
                        festival="diwali_2024",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000,
                    )

                    # Verify analytics was recorded and result returned
                    mock_record.assert_called_once()
                    assert result is not None
                    assert result.get("prediction") is not None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_orchestrate_persists_results(self):
        """P1: Should persist prediction results."""
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
        )

        # Mock prediction result with proper structure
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
            ):
                with patch(
                    "backend.domain.prediction.orchestrator.persistence.save_prediction_run"
                ) as mock_save:
                    result = await orchestrate_festival_prediction(
                        city="jaipur",
                        festival="diwali_2024",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000,
                    )

                    # Verify persistence was called and result returned
                    mock_save.assert_called_once()
                    assert result is not None
