"""Unit tests for Predictions API Routes.

Standard: 2026 Industrial ASGI (AsyncClient + ASGITransport)
Hierarchy: Success, Failure, Edge, Security
"""

import pytest
import httpx
from unittest.mock import AsyncMock, patch


@pytest.fixture
async def prediction_client():
    from backend.api.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.mark.unit
@pytest.mark.asyncio
class TestSuccessCases:
    """Tests for happy path scenarios across all prediction endpoints."""

    async def test_predict_festival_sales_success(self, prediction_client, bypass_auth):
        """Should return prediction for valid festival request."""
        mock_result = {
            "prediction": {"uplift": 2.5, "confidence": 0.85},
            "factors": {"festival": "diwali", "city": "jaipur"},
            "confidence": 0.85,
            "city": "jaipur",
        }

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            response = await prediction_client.post(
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

    async def test_batch_predict_success(self, prediction_client, bypass_auth):
        """Batch prediction should handle multiple cities."""
        mock_result = {
            "count": 2,
            "predictions": {
                "mumbai": {"prediction": {"expected_uplift_percent": 250.0}},
                "delhi": {"prediction": {"expected_uplift_percent": 200.0}},
            },
            "errors": [],
        }

        with patch(
            "backend.api.routes.predictions.batch_predict_festivals",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            response = await prediction_client.post(
                "/api/v1/predictions/batch-predict",
                json={"cities": ["mumbai", "delhi"], "festival": "diwali"},
            )

        assert response.status_code == 200
        assert response.json()["count"] == 2

    async def test_get_upcoming_festivals_success(self, prediction_client, bypass_auth):
        """Should return list of upcoming festivals."""
        mock_result = {
            "city": "mumbai",
            "total": 1,
            "upcoming_festivals": [
                {"name": "Diwali", "id": "diwali", "commercial_impact": 5}
            ],
        }

        with patch(
            "backend.api.routes.predictions.get_upcoming_festivals_for_city",
            return_value=mock_result,
        ):
            response = await prediction_client.get(
                "/api/v1/predictions/festivals/mumbai"
            )

        assert response.status_code == 200
        assert response.json()["city"] == "mumbai"


@pytest.mark.unit
@pytest.mark.asyncio
class TestFailureCases:
    """Tests for error handling (400, 422, 500)."""

    async def test_predict_festival_validation_error(
        self, prediction_client, bypass_auth
    ):
        """Should return 400 for business logic validation errors."""
        from backend.domain.prediction.orchestrator import PredictionValidationError

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            side_effect=PredictionValidationError("Invalid city"),
        ):
            response = await prediction_client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "invalid_city",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "historical_avg_daily_sales": 50000,
                },
            )

        assert response.status_code == 400
        assert "Invalid city" in response.json()["error"]

    async def test_predict_festival_pydantic_error_returns_422(
        self, prediction_client, bypass_auth
    ):
        """Should return 422 for Pydantic schema validation errors."""
        response = await prediction_client.post(
            "/api/v1/predictions/festival",
            json={
                "city": "mumbai",
                "historical_avg_daily_sales": -1000.0,  # Negative sales invalid
            },
        )
        assert response.status_code == 422

    async def test_predict_festival_service_error_returns_500(
        self, prediction_client, bypass_auth
    ):
        """Should return 500 for critical service failures."""
        from backend.domain.prediction.orchestrator import PredictionServiceError

        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            side_effect=PredictionServiceError("Model failure"),
        ):
            response = await prediction_client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "jaipur",
                    "business_type": "jewelry",
                    "festival": "diwali_2024",
                    "historical_avg_daily_sales": 50000,
                },
            )

        assert response.status_code == 500


@pytest.mark.unit
@pytest.mark.asyncio
class TestEdgeCases:
    """Tests for edge cases like partial failures and caching behavior."""

    async def test_batch_predict_partial_failure(self, prediction_client, bypass_auth):
        """Batch should return mixed results if one city fails."""
        mock_result = {
            "count": 1,
            "predictions": {
                "mumbai": {"prediction": {"expected_uplift_percent": 250.0}}
            },
            "errors": [{"city": "delhi", "error": "Invalid city"}],
        }

        with patch(
            "backend.api.routes.predictions.batch_predict_festivals",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            response = await prediction_client.post(
                "/api/v1/predictions/batch-predict",
                json={"cities": ["mumbai", "delhi"], "festival": "diwali"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1
        assert len(data["errors"]) == 1

    async def test_cache_headers_present(self, prediction_client, bypass_auth):
        """Response should include standard cache headers."""
        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction",
            new_callable=AsyncMock,
            return_value={"prediction": {}, "city": "jaipur"},
        ):
            response = await prediction_client.get(
                "/api/v1/predictions/festivals/jaipur"
            )

        assert "cache-control" in response.headers
