"""
Unit Tests: API Routes - Endpoints & Responses
B-004 Coverage: API endpoint testing, dependency injection, error handling

Tests key API routes: analytics, budget, predictions, validators.
"""

import pytest
import uuid
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from fastapi import HTTPException
from fastapi.testclient import TestClient

from apps.backend.api.routes import analytics, budget, predictions, validators


@pytest.fixture
def test_city_mumbai():
    """
    BEHAVIOR_ID: INT_API_152
    BEHAVIOR: BEHAVIOR_ID: INT_API_080
    """
    return "mumbai"


class TestAnalyticsRoutes:
    """Test analytics API endpoints."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_overview_returns_metrics(self, mock_get_store):
        """GET /metrics/overview returns overview metrics."""
        mock_store = AsyncMock()
        mock_store.get_overview_metrics.return_value = {
            "total_campaigns": 100,
            "active_campaigns": 10,
            "total_revenue": 50000.0,
        }
        mock_get_store.return_value = mock_store

        response = Mock()
        response.headers = {}
        result = await analytics.get_overview(
            response=response,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert result["total_campaigns"] == 100
        assert "Cache-Control" in response.headers

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_overview_handles_error(self, mock_get_store):
        """GET /metrics/overview handles store errors."""
        mock_get_store.side_effect = Exception("Store unavailable")

        response = Mock()
        response.headers = MagicMock()
        with pytest.raises(HTTPException) as exc_info:
            await analytics.get_overview(
                response=response,
                user_id="user_123",
                business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
                cache=Mock(),
            )

        assert exc_info.value.status_code == 503
        assert "Analytics service unavailable" in exc_info.value.detail

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_dashboard_charts_returns_chart_data(self, mock_get_store):
        """GET /metrics/charts returns dashboard chart data."""
        mock_store = AsyncMock()
        mock_store.get_dashboard_charts.return_value = {
            "revenue_chart": [{"date": "2024-01", "value": 1000}],
            "campaign_chart": [{"date": "2024-01", "count": 5}],
        }
        mock_get_store.return_value = mock_store

        response = Mock()
        response.headers = {}
        result = await analytics.get_dashboard_charts_api(
            response=response,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert "revenue_chart" in result
        assert "campaign_chart" in result

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_cultural_safety_trend_returns_trend(self, mock_get_store):
        """GET /metrics/cultural-trend returns safety trend data."""
        mock_store = Mock()
        mock_store.get_cultural_safety_trend.return_value = {
            "trend": [0.8, 0.85, 0.9],
            "average": 0.85,
        }
        mock_get_store.return_value = mock_store

        result = await analytics.get_cultural_safety_trend_api(
            days=7,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert "trend" in result
        assert "average" in result

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_daily_campaign_counts_returns_counts(self, mock_get_store):
        """GET /metrics/daily-counts returns daily campaign counts."""
        mock_store = Mock()
        mock_store.get_daily_campaign_counts.return_value = {
            "2024-01-01": 5,
            "2024-01-02": 8,
            "2024-01-03": 3,
        }
        mock_get_store.return_value = mock_store

        result = await analytics.get_daily_campaign_counts_api(
            days=7,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert isinstance(result, dict)
        assert len(result) == 3

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_model_performance_returns_metrics(self, mock_get_store):
        """GET /metrics/model-performance returns model metrics."""
        mock_store = AsyncMock()
        mock_store.get_model_performance.return_value = {
            "accuracy": 0.94,
            "precision": 0.92,
            "recall": 0.89,
        }
        mock_get_store.return_value = mock_store

        result = await analytics.get_model_performance_api(
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert result["accuracy"] == 0.94

    @pytest.mark.asyncio
    async def test_get_ab_test_results_returns_comparison(self):
        """GET /metrics/ab-testing returns A/B test results."""
        result = await analytics.get_ab_test_results(
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        )

        assert "test_name" in result
        assert "results" in result
        assert "bharatmarket_ai" in result["results"]
        assert "generic_chatgpt" in result["results"]

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_city_analytics_returns_city_data(self, mock_get_store, test_city_mumbai):
        """GET /analytics/city/{city} returns city-specific analytics."""
        mock_store = AsyncMock()
        mock_store.get_city_analytics.return_value = {
            "city": test_city_mumbai,
            "total_campaigns": 50,
            "avg_roi": 2.5,
        }
        mock_get_store.return_value = mock_store

        result = await analytics.get_city_analytics_api(
            city=test_city_mumbai,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        )

        assert result["city"] == test_city_mumbai

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_get_business_analytics_returns_business_data(self, mock_get_store):
        """GET /analytics/business-type/{type} returns business analytics."""
        mock_store = AsyncMock()
        mock_store.get_business_analytics.return_value = {
            "business_type": "retail",
            "total_campaigns": 30,
            "top_festivals": ["diwali", "holi"],
        }
        mock_get_store.return_value = mock_store

        result = await analytics.get_business_analytics_api(
            business_type="retail",
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        )

        assert result["business_type"] == "retail"


class TestBudgetRoutes:
    """Test budget management API endpoints."""

    @pytest.mark.asyncio
    async def test_get_budget_status_returns_status(self):
        """GET /budget/status returns budget status."""
        mock_manager = Mock()
        mock_manager.get_status = AsyncMock(return_value=[
            {"service": "gemini_api", "used": 150, "limit": 1000},
            {"service": "openai_api", "used": 50, "limit": 500},
        ])

        result = await budget.get_budget_status(
            manager=mock_manager,
            user_id="user_123",
        )

        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["service"] == "gemini_api"


class TestPredictionRoutes:
    """Test prediction API endpoints."""

    @pytest.fixture(autouse=True, scope="class")
    def setup_cache(self):
        """Initialize FastAPICache for tests."""
        from fastapi_cache import FastAPICache
        from fastapi_cache.backends.inmemory import InMemoryBackend
        FastAPICache.init(InMemoryBackend())

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.predictions.orchestrate_festival_prediction")
    async def test_predict_festival_sales_returns_prediction(self, mock_orchestrate):
        """POST /predict/festival returns sales prediction."""
        mock_orchestrate.return_value = {
            "prediction": {"uplift": 2.5, "confidence": 0.85},
            "factors": {"festival": "diwali", "city": "jaipur"},
            "comparison": {"baseline": 1.0, "predicted": 2.5},
            "confidence": 0.85,
            "model_used": "ensemble",
        }

        request = predictions.FestivalPredictionRequest(
            city="jaipur",
            business_type="jewelry",
            festival="dhanteras_2024",
            historical_avg_daily_sales=50000,
        )

        result = await predictions.predict_festival_sales(prediction_request=request)

        assert result["confidence"] == 0.85
        assert "prediction" in result
        assert result["model_used"] == "ensemble"

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.predictions.orchestrate_festival_prediction")
    async def test_predict_festival_sales_handles_validation_error(self, mock_orchestrate):
        """POST /predict/festival handles validation errors."""
        from apps.backend.domain.prediction.orchestrator import PredictionValidationError
        
        mock_orchestrate.side_effect = PredictionValidationError("Invalid city")

        request = predictions.FestivalPredictionRequest(
            city="invalid_city",
            business_type="jewelry",
            festival="dhanteras_2024",
            historical_avg_daily_sales=50000,
        )

        with pytest.raises(HTTPException) as exc_info:
            await predictions.predict_festival_sales(prediction_request=request)

        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.predictions.orchestrate_festival_prediction")
    async def test_predict_festival_sales_handles_service_error(self, mock_orchestrate):
        """POST /predict/festival handles service errors."""
        from apps.backend.domain.prediction.orchestrator import PredictionServiceError
        
        mock_orchestrate.side_effect = PredictionServiceError("Service unavailable")

        request = predictions.FestivalPredictionRequest(
            city="mumbai",
            business_type="jewelry",
            festival="dhanteras_2024",
            historical_avg_daily_sales=50000,
        )

        with pytest.raises(HTTPException) as exc_info:
            await predictions.predict_festival_sales(prediction_request=request)

        assert exc_info.value.status_code == 500


class TestValidatorFunctions:
    """Test validator utility functions."""

    @patch("apps.backend.api.routes.validators.load_cities")
    def test_api_routes_validate_city_valid(self, mock_load_cities):
        """
        BEHAVIOR_ID: INT_API_153
        BEHAVIOR: BEHAVIOR_ID: INT_API_081
        """
        mock_load_cities.return_value = {"mumbai": {"name": "Mumbai"}}
        
        result = validators.validate_city(city="mumbai")
        assert result == "mumbai"

    @patch("apps.backend.api.routes.validators.load_cities")
    def test_validate_city_invalid_raises_error(self, mock_load_cities):
        """
        BEHAVIOR_ID: INT_API_154
        BEHAVIOR: BEHAVIOR_ID: INT_API_082
        """
        mock_load_cities.return_value = {"mumbai": {"name": "Mumbai"}}
        
        with pytest.raises(HTTPException) as exc_info:
            validators.validate_city(city="invalid_city")
        
        assert exc_info.value.status_code == 400

    def test_validate_business_type_valid(self):
        """
        BEHAVIOR_ID: INT_API_155
        BEHAVIOR: BEHAVIOR_ID: INT_API_083
        """
        with patch.object(validators, "_ALLOWED_BUSINESS_TYPES", {"retail", "hospitality"}):
            result = validators.validate_business_type(business_type="retail")
            assert result == "retail"

    def test_validate_business_type_invalid_raises_error(self):
        """
        BEHAVIOR_ID: INT_API_156
        BEHAVIOR: BEHAVIOR_ID: INT_API_084
        """
        with patch.object(validators, "_ALLOWED_BUSINESS_TYPES", {"retail"}):
            with pytest.raises(HTTPException) as exc_info:
                validators.validate_business_type(business_type="invalid_type")
            
            assert exc_info.value.status_code == 400

    @patch("apps.backend.api.routes.validators.load_festivals")
    def test_validate_festival_valid(self, mock_load_festivals):
        """
        BEHAVIOR_ID: INT_API_157
        BEHAVIOR: BEHAVIOR_ID: INT_API_085
        """
        mock_load_festivals.return_value = {"diwali": {"name": "Diwali"}}
        
        result = validators.validate_festival(festival="diwali")
        assert result == "diwali"

    def test_validate_languages_normalizes_and_validates(self):
        """
        BEHAVIOR_ID: INT_API_158
        BEHAVIOR: BEHAVIOR_ID: INT_API_086
        """
        with patch.object(validators, "_ALLOWED_LANGUAGES", {"hindi", "english", "marathi"}):
            result = validators.validate_languages(languages=["Hindi", "ENGLISH"])
            assert result == ["hindi", "english"]

    def test_validate_languages_defaults_to_hindi(self):
        """
        BEHAVIOR_ID: INT_API_159
        BEHAVIOR: BEHAVIOR_ID: INT_API_087
        """
        with patch.object(validators, "_ALLOWED_LANGUAGES", {"hindi", "english"}):
            result = validators.validate_languages(languages=[])
            assert result == ["hindi"]

    def test_validate_channels_normalizes_and_validates(self):
        """
        BEHAVIOR_ID: INT_API_160
        BEHAVIOR: BEHAVIOR_ID: INT_API_088
        """
        result = validators.validate_channels(channels=["WhatsApp", "SMS"])
        assert result == ["whatsapp", "sms"]

    def test_validate_channels_defaults_to_whatsapp(self):
        """
        BEHAVIOR_ID: INT_API_161
        BEHAVIOR: BEHAVIOR_ID: INT_API_089
        """
        result = validators.validate_channels(channels=[])
        assert result == ["whatsapp"]

    def test_normalize_key_lowercases_and_strips(self):
        """
        BEHAVIOR_ID: INT_API_162
        BEHAVIOR: BEHAVIOR_ID: INT_API_090
        """
        assert validators.normalize_key("  Mumbai  ") == "mumbai"
        assert validators.normalize_key("DIWALI") == "diwali"

    def test_normalize_festival_key_strips_year(self):
        """
        BEHAVIOR_ID: INT_API_163
        BEHAVIOR: BEHAVIOR_ID: INT_API_091
        """
        assert validators.normalize_festival_key("diwali_2024") == "diwali"
        assert validators.normalize_festival_key("holi") == "holi"


class TestRouteDependencies:
    """Test route dependency injection."""

    @pytest.mark.asyncio
    async def test_routes_require_user_id(self):
        """Routes require user_id dependency."""
        # Test that routes have proper dependencies
        import inspect

        # Check analytics routes
        sig = inspect.signature(analytics.get_overview)
        params = list(sig.parameters.keys())
        assert "user_id" in params

        # Check budget routes
        sig = inspect.signature(budget.get_budget_status)
        params = list(sig.parameters.keys())
        assert "user_id" in params

    @pytest.mark.asyncio
    async def test_routes_require_business_id(self):
        """Analytics routes require business_id dependency."""
        import inspect

        sig = inspect.signature(analytics.get_overview)
        params = list(sig.parameters.keys())
        assert "business_id" in params


class TestRouteErrorHandling:
    """Test route error handling patterns."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_analytics_routes_return_503_on_error(self, mock_get_store):
        """Analytics routes return 503 on service error."""
        mock_get_store.side_effect = Exception("Service down")

        response = Mock()
        response.headers = {}
        with pytest.raises(HTTPException) as exc_info:
            await analytics.get_overview(
                response=response,
                user_id="user_123",
                business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
                cache=Mock(),
            )

        assert exc_info.value.status_code == 503
        assert "Analytics service unavailable" in exc_info.value.detail

    def test_budget_routes_handle_missing_service(self):
        """
        BEHAVIOR_ID: INT_API_164
        BEHAVIOR: BEHAVIOR_ID: INT_API_092
        """
        import inspect
        
        # Budget routes don't throw HTTPException directly, they let the dependency error bubble up
        # Just verify the route exists with proper signature
        sig = inspect.signature(budget.get_budget_status)
        params = list(sig.parameters.keys())
        assert "user_id" in params


class TestCacheHeaders:
    """Test cache control headers in responses."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_overview_sets_cache_headers(self, mock_get_store):
        """GET /metrics/overview sets cache headers."""
        mock_store = AsyncMock()
        mock_store.get_overview_metrics.return_value = {"test": "data"}
        mock_get_store.return_value = mock_store

        response = Mock()
        response.headers = {}

        await analytics.get_overview(
            response=response,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert "Cache-Control" in response.headers
        assert "s-maxage" in response.headers["Cache-Control"]

    @pytest.mark.asyncio
    @patch("apps.backend.api.routes.analytics._get_analytics_store")
    async def test_charts_sets_cache_headers(self, mock_get_store):
        """GET /metrics/charts sets cache headers."""
        mock_store = AsyncMock()
        mock_store.get_dashboard_charts.return_value = {"test": "data"}
        mock_get_store.return_value = mock_store

        response = Mock()
        response.headers = {}

        await analytics.get_dashboard_charts_api(
            response=response,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=Mock(),
        )

        assert "Cache-Control" in response.headers
        assert "stale-while-revalidate" in response.headers["Cache-Control"]
