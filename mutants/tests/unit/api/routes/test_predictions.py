"""Elite tests for Predictions API Routes - Contract testing.

Tests for predictions.py covering:
- POST /predictions/festival endpoint
- GET /predictions/festivals endpoint  
- POST /predictions/batch endpoint
- Input validation via Pydantic
- Error handling (400, 500)
- Response contract validation

FastAPI TestClient for contract testing.
"""

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from tests.conftest import TEST_AUTH_TOKEN
from backend.api.main import app
from backend.api.clerk_auth import ClerkAuthMiddleware

# Store original ClerkAuthMiddleware.__call__ at module import time
_original_clerk_call = ClerkAuthMiddleware.__call__

@pytest.fixture(autouse=True)
def bypass_auth_middleware():
    """Bypass ClerkAuthMiddleware by patching its __call__ method."""
    
    async def bypass_call(self, scope, receive, send):
        """ASGI bypass that sets user_id in scope and calls app directly."""
        if scope["type"] == "http":
            if "state" not in scope:
                scope["state"] = {}
            scope["state"]["user_id"] = "user_123"
        return await self.app(scope, receive, send)
    
    ClerkAuthMiddleware.__call__ = bypass_call
    yield
    ClerkAuthMiddleware.__call__ = _original_clerk_call


@pytest.mark.unit
@pytest.mark.critical
class TestPredictionsFestivalEndpoint:
    """Elite tests for POST /predictions/festival - CORE ENDPOINT."""
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_post_festival_prediction_valid_request_returns_200(self):
        """CRITICAL: Valid request returns 200 with prediction result.
        
        Contract: Happy path returns prediction structure.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.orchestrate_festival_prediction", new_callable=AsyncMock) as mock_orchestrate:
            mock_orchestrate.return_value = {
                "prediction": {
                    "expected_uplift_percent": 250.0,
                    "confidence": 0.85,
                    "peak_days": [1, 2, 3],
                    "expected_revenue": {"normal_period": 50000, "festival_period": 175000},
                },
                "factors": {"festival_strength": "very_high"},
                "comparison": {"previous_year": 220.0},
                "confidence": 0.85,
                "model_used": "timegpt",
            }
            
            response = client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "mumbai",
                    "festival": "diwali",
                    "business_type": "jewelry",
                    "historical_avg_daily_sales": 50000.0,
                },
            )
        
        assert response.status_code == 200
        data = response.json()
        assert "prediction" in data
        assert data["prediction"]["expected_uplift_percent"] == 250.0
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_post_festival_prediction_invalid_city_returns_400(self):
        """CRITICAL: Invalid city returns 400 validation error.
        
        Contract: Input validation failure returns 400.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.orchestrate_festival_prediction", new_callable=AsyncMock) as mock_orchestrate:
            from backend.domain.prediction.orchestrator import PredictionValidationError
            mock_orchestrate.side_effect = PredictionValidationError("Invalid city: unknown_city")
            
            response = client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "unknown_city",
                    "festival": "diwali",
                    "business_type": "jewelry",
                    "historical_avg_daily_sales": 50000.0,
                },
            )
        
        assert response.status_code == 400
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_post_festival_prediction_negative_sales_returns_400(self):
        """CRITICAL: Negative sales returns 400 validation error.
        
        Contract: Business rule validation via Pydantic.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        response = client.post(
            "/api/v1/predictions/festival",
            json={
                "city": "mumbai",
                "festival": "diwali",
                "business_type": "jewelry",
                "historical_avg_daily_sales": -1000.0,  # Invalid
            },
        )
        
        # Pydantic validation should reject negative value
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_post_festival_prediction_service_error_returns_500(self):
        """CRITICAL: Service failure returns 500 with error detail.
        
        Contract: Internal error handling.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.orchestrate_festival_prediction", new_callable=AsyncMock) as mock_orchestrate:
            from backend.domain.prediction.orchestrator import PredictionServiceError
            mock_orchestrate.side_effect = PredictionServiceError("Prediction service unavailable")
            
            response = client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "mumbai",
                    "festival": "diwali",
                    "business_type": "jewelry",
                    "historical_avg_daily_sales": 50000.0,
                },
            )
        
        assert response.status_code == 500


@pytest.mark.unit
@pytest.mark.high
class TestPredictionsBatchEndpoint:
    """Elite tests for POST /predictions/batch - Bulk operations."""
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_post_batch_predict_multiple_cities(self):
        """HIGH: Batch prediction handles multiple cities.
        
        Contract: Returns predictions for all requested cities.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.batch_predict_festivals", new_callable=AsyncMock) as mock_batch:
            mock_batch.return_value = {
                "count": 3,
                "predictions": {
                    "mumbai": {"prediction": {"expected_uplift_percent": 250.0}},
                    "delhi": {"prediction": {"expected_uplift_percent": 200.0}},
                    "bangalore": {"prediction": {"expected_uplift_percent": 220.0}},
                },
                "errors": [],
            }
            
            response = client.post(
                "/api/v1/predictions/batch-predict",
                json={
                    "cities": ["mumbai", "delhi", "bangalore"],
                    "festival": "diwali"
                },
            )
        
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 3
        assert len(data["predictions"]) == 3
        assert len(data["errors"]) == 0
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_batch_predict_handles_partial_failure(self):
        """HIGH: Partial failure returns successes + errors separately.
        
        Resilience: Some cities may fail, others succeed.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.batch_predict_festivals", new_callable=AsyncMock) as mock_batch:
            mock_batch.return_value = {
                "count": 2,
                "predictions": {
                    "mumbai": {"prediction": {"expected_uplift_percent": 250.0}},
                    "delhi": {"prediction": {"expected_uplift_percent": 200.0}},
                },
                "errors": [
                    {"city": "unknown_city", "error": "Invalid city"},
                ],
            }
            
            response = client.post(
                "/api/v1/predictions/batch-predict",
                json={
                    "cities": ["mumbai", "delhi", "unknown_city"],
                    "festival": "diwali"
                },
            )
        
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert len(data["errors"]) == 1
        assert data["errors"][0]["city"] == "unknown_city"


@pytest.mark.unit
@pytest.mark.medium
class TestPredictionsFestivalsEndpoint:
    """Elite tests for GET /predictions/festivals."""
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_festivals_for_city_returns_list(self):
        """MEDIUM: Returns list of upcoming festivals for city.
        
        Contract: Festival list with metadata.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.get_upcoming_festivals_for_city") as mock_get:
            mock_get.return_value = {
                "city": "mumbai",
                "total": 3,
                "upcoming_festivals": [
                    {"name": "Diwali", "id": "diwali", "commercial_impact": 5},
                    {"name": "Holi", "id": "holi", "commercial_impact": 4},
                    {"name": "Eid", "id": "eid", "commercial_impact": 5},
                ],
            }
            
            response = client.get("/api/v1/predictions/festivals/mumbai")
        
        assert response.status_code == 200
        data = response.json()
        assert data["city"] == "mumbai"
        assert data["total"] == 3
        assert len(data["upcoming_festivals"]) == 3
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_festivals_invalid_city_returns_400(self):
        """MEDIUM: Invalid city returns 400.
        """
        from fastapi.testclient import TestClient
        from backend.api.main import app
        
        client = TestClient(app, headers={"x-test-token": TEST_AUTH_TOKEN})
        
        with patch("backend.api.routes.predictions.get_upcoming_festivals_for_city") as mock_get:
            from backend.domain.prediction.orchestrator import PredictionValidationError
            mock_get.side_effect = PredictionValidationError("Invalid city")
            
            response = client.get("/api/v1/predictions/festivals/invalid_city_xyz")
        
        assert response.status_code == 400
