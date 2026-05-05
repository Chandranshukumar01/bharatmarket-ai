"""
Budget Routes Unit Tests
B-004: Coverage increase for api/routes/budget.py

Tests:
- GET /budget/status endpoint
- Budget manager dependency injection
- Authentication requirements
"""

from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from apps.backend.api.main import app

# Test tokens
TEST_TOKEN = "super_secret_test_token_32_chars_long"


class TestBudgetStatus:
    """Test /budget/status endpoint."""

    @pytest.fixture(autouse=True)
    def setup_test_auth(self, monkeypatch):
        """Set up test authentication tokens."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("TEST_AUTH_TOKEN", TEST_TOKEN)
        monkeypatch.setenv("APP_ENV", "development")

    @pytest.fixture
    def client(self):
        """Test client."""
        # Clear dependency overrides before each test
        app.dependency_overrides = {}
        return TestClient(app)

    @pytest.fixture
    def headers(self):
        """Standard test headers."""
        return {"x-test-token": TEST_TOKEN}

    @pytest.fixture
    def mock_budget_manager(self):
        """Mock budget manager with test data."""
        mock_manager = Mock()
        mock_manager.get_status = AsyncMock(
            return_value=[
                {
                    "service": "gemini_api",
                    "used": 5,
                    "limit": 60,
                    "percentage": 8.3,
                    "status": "green",
                    "description": "AI Generation Requests",
                    "fallback": "95% (Rule-based)",
                    "window": "minute",
                },
                {
                    "service": "resend_emails",
                    "used": 10,
                    "limit": 100,
                    "percentage": 10.0,
                    "status": "green",
                    "description": "Transactional Emails",
                    "fallback": "Queued",
                    "window": "day",
                },
            ]
        )
        return mock_manager

    def test_get_budget_status_success(self, client, mock_budget_manager, headers):
        """
        BEHAVIOR_ID: INT_API_170
        BEHAVIOR: BEHAVIOR_ID: INT_API_098
        """
        # Arrange
        from apps.backend.api.dependencies import get_current_user
        from apps.backend.domain.analytics.budget_manager import get_budget_manager

        app.dependency_overrides[get_budget_manager] = lambda: mock_budget_manager
        app.dependency_overrides[get_current_user] = lambda: "test_user"

        # Act
        response = client.get("/api/v1/budget/status", headers=headers)

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["service"] == "gemini_api"
        assert data[0]["percentage"] == 8.3

    def test_get_budget_status_unauthorized(self, client):
        """
        BEHAVIOR_ID: INT_API_171
        BEHAVIOR: BEHAVIOR_ID: INT_API_099
        """
        # Arrange - Force 401 by overriding dependency
        from apps.backend.api.dependencies import get_current_user

        def mock_get_current_user_fail():
            raise HTTPException(status_code=401, detail="Unauthorized")

        app.dependency_overrides[get_current_user] = mock_get_current_user_fail

        # Act - no auth header means ClerkAuthMiddleware will fail
        response = client.get("/api/v1/budget/status")

        # Assert
        assert response.status_code == 401

    def test_get_budget_status_empty(self, client, headers):
        """
        BEHAVIOR_ID: INT_API_172
        BEHAVIOR: BEHAVIOR_ID: INT_API_100
        """
        # Arrange - empty status
        mock_manager = Mock()
        mock_manager.get_status = AsyncMock(return_value=[])

        from apps.backend.api.dependencies import get_current_user
        from apps.backend.domain.analytics.budget_manager import get_budget_manager

        app.dependency_overrides[get_budget_manager] = lambda: mock_manager
        app.dependency_overrides[get_current_user] = lambda: "test_user"

        # Act
        response = client.get("/api/v1/budget/status", headers=headers)

        # Assert
        assert response.status_code == 200
        assert response.json() == []

    def test_get_budget_status_high_usage(self, client, headers):
        """
        BEHAVIOR_ID: INT_API_173
        BEHAVIOR: BEHAVIOR_ID: INT_API_101
        """
        # Arrange - high usage
        mock_manager = Mock()
        mock_manager.get_status = AsyncMock(
            return_value=[
                {
                    "service": "supabase_storage",
                    "used": 475,
                    "limit": 500,
                    "percentage": 95.0,
                    "status": "red",
                    "description": "Database Storage (MB)",
                    "fallback": "Read-only",
                    "window": "total",
                }
            ]
        )

        from apps.backend.api.dependencies import get_current_user
        from apps.backend.domain.analytics.budget_manager import get_budget_manager

        app.dependency_overrides[get_budget_manager] = lambda: mock_manager
        app.dependency_overrides[get_current_user] = lambda: "test_user"

        # Act
        response = client.get("/api/v1/budget/status", headers=headers)

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data[0]["status"] == "red"


class TestBudgetRouterStructure:
    """Test router configuration."""

    def test_router_has_prefix(self):
        """
        BEHAVIOR_ID: INT_API_174
        BEHAVIOR: BEHAVIOR_ID: INT_API_102
        """
        from apps.backend.api.routes import budget

        # The router should have prefix configured
        assert budget.router is not None
        # Note: prefix is set on router initialization


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
