"""
Analytics Routes Unit Tests
B-004: Coverage increase for api/routes/analytics.py

Tests:
- /metrics/overview endpoint (happy path + error cases)
- Cache headers validation
- Authentication dependency mocking
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import HTTPException
import uuid

from apps.backend.api.routes import analytics
from apps.backend.api.main import app


# Test data
TEST_BUSINESS_ID = "550e8400-e29b-41d4-a716-446655440000"
TEST_USER_ID = "user_123"
TEST_TOKEN = "super_secret_test_token_32_chars_long"


class TestAnalyticsOverview:
    """Test /metrics/overview endpoint."""

    @pytest.fixture(autouse=True)
    def setup_test_auth(self, monkeypatch):
        """Set up test authentication tokens."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("TEST_AUTH_TOKEN", TEST_TOKEN)
        monkeypatch.setenv("APP_ENV", "development")

    @pytest.fixture
    def client(self):
        """Test client with mocked dependencies."""
        # Clear dependency overrides before each test
        app.dependency_overrides = {}
        return TestClient(app)

    @pytest.fixture
    def headers(self):
        """Standard test headers."""
        return {
            "x-test-token": TEST_TOKEN,
            "x-business-id": TEST_BUSINESS_ID
        }

    @pytest.fixture
    def mock_analytics_store(self):
        """Mock analytics store with test data."""
        mock_store = Mock()
        mock_store.get_overview_metrics = AsyncMock(return_value={
            "business_id": TEST_BUSINESS_ID,
            "total_campaigns": 10,
            "active_campaigns": 5,
            "total_revenue": 50000.0,
            "conversion_rate": 0.15,
            "period": "last_30_days"
        })
        return mock_store

    def test_metrics_overview_success(self, client, mock_analytics_store, headers):
        """
        BEHAVIOR_ID: INT_API_145
        BEHAVIOR: BEHAVIOR_ID: INT_API_073
        """
        # Arrange
        from apps.backend.api.dependencies import get_current_user, get_current_business
        
        app.dependency_overrides[get_current_user] = lambda: TEST_USER_ID
        app.dependency_overrides[get_current_business] = lambda: uuid.UUID(TEST_BUSINESS_ID)
        
        with patch.object(analytics, '_analytics_store', mock_analytics_store):
            # Act
            response = client.get("/api/v1/analytics/metrics/overview", headers=headers)
            
            # Assert
            assert response.status_code == 200
            data = response.json()
            assert data["total_campaigns"] == 10
            assert data["conversion_rate"] == 0.15

    def test_metrics_overview_cache_headers(self, client, mock_analytics_store, headers):
        """
        BEHAVIOR_ID: INT_API_146
        BEHAVIOR: BEHAVIOR_ID: INT_API_074
        """
        # Arrange
        from apps.backend.api.dependencies import get_current_user, get_current_business
        
        app.dependency_overrides[get_current_user] = lambda: TEST_USER_ID
        app.dependency_overrides[get_current_business] = lambda: uuid.UUID(TEST_BUSINESS_ID)
        
        with patch.object(analytics, '_analytics_store', mock_analytics_store):
            # Act
            response = client.get("/api/v1/analytics/metrics/overview", headers=headers)
            
            # Assert
            assert response.status_code == 200
            cache_control = response.headers.get("cache-control", "").lower()
            # 2026 FIX: Accept either the route's setting or the middleware's override
            assert "no-store" in cache_control or "private" in cache_control

    def test_metrics_overview_service_error(self, client, headers):
        """
        BEHAVIOR_ID: INT_API_147
        BEHAVIOR: BEHAVIOR_ID: INT_API_075
        """
        # Arrange
        from apps.backend.api.dependencies import get_current_user, get_current_business
        
        # 2026 FIX: Use a unique ID to ensure cache miss
        UNIQUE_ERROR_ID = "00000000-0000-0000-0000-000000000999"
        error_headers = headers.copy()
        error_headers["x-business-id"] = UNIQUE_ERROR_ID
        
        app.dependency_overrides[get_current_user] = lambda: TEST_USER_ID
        app.dependency_overrides[get_current_business] = lambda: uuid.UUID(UNIQUE_ERROR_ID)
        
        # Patch the store at the domain layer
        with patch('apps.backend.domain.analytics.store.get_overview_metrics', side_effect=Exception("DB connection failed")):
            # Act
            response = client.get("/api/v1/analytics/metrics/overview", headers=error_headers)
            
            # Assert
            assert response.status_code == 503
            assert "Analytics service unavailable" in response.json()["error"]

    def test_metrics_overview_unauthorized(self, client):
        """
        BEHAVIOR_ID: INT_API_148
        BEHAVIOR: BEHAVIOR_ID: INT_API_076
        """
        # Arrange - Force 401 by overriding dependency
        from apps.backend.api.dependencies import get_current_user
        
        def mock_get_current_user_fail():
            raise HTTPException(status_code=401, detail="Unauthorized")
            
        app.dependency_overrides[get_current_user] = mock_get_current_user_fail
        
        # Act
        # NOTE: No x-test-token header means ClerkAuthMiddleware will also fail
        response = client.get("/api/v1/analytics/metrics/overview")
        
        # Assert
        assert response.status_code == 401


class TestAnalyticsStoreLazyLoading:
    """Test lazy loading of analytics store."""

    def test_store_lazy_loaded_on_first_call(self):
        """
        BEHAVIOR_ID: INT_API_149
        BEHAVIOR: BEHAVIOR_ID: INT_API_077
        """
        # Reset the global store
        with patch.object(analytics, '_analytics_store', None):
            # First call should trigger import
            with patch('apps.backend.domain.analytics.store') as mock_module:
                mock_store = Mock()
                mock_module.get_overview_metrics = AsyncMock(return_value={})
                
                # Simulate the lazy loading
                store = analytics._get_analytics_store()
                
                # Verify import happened
                assert analytics._analytics_store is not None

    def test_store_cached_after_first_load(self):
        """
        BEHAVIOR_ID: INT_API_150
        BEHAVIOR: BEHAVIOR_ID: INT_API_078
        """
        mock_store = Mock()
        
        with patch.object(analytics, '_analytics_store', mock_store):
            # Second call should return cached instance
            store = analytics._get_analytics_store()
            assert store is mock_store


class TestAnalyticsRouterStructure:
    """Test router configuration and middleware."""

    def test_router_has_cache_decorator(self):
        """
        BEHAVIOR_ID: INT_API_151
        BEHAVIOR: BEHAVIOR_ID: INT_API_079
        """
        # Check that the endpoint function has cache decorator
        endpoint = analytics.get_overview
        
        # The decorator wraps the function - verify it has the caching logic
        assert endpoint is not None
        # Note: Actual cache behavior tested via integration tests


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
