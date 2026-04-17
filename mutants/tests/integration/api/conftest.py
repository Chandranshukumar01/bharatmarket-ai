"""API test fixtures."""

import sys
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# Mock Clerk middleware for integration tests
class MockClerkAuthMiddleware:
    """Mock that bypasses all auth for integration testing."""
    def __init__(self, app, **kwargs):
        self.app = app
        self.test_user_id = kwargs.get('test_user_id', 'test-user-123')
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        scope.setdefault("state", {})["user_id"] = self.test_user_id
        return await self.app(scope, receive, send)

@pytest.fixture(autouse=True, scope="module")
def mock_clerk_auth():
    """Fixture that patches Clerk auth for the duration of API integration tests.
    
    This replaces the destructive global sys.modules patch to prevent 
    pollution of unit tests in the same session.
    """
    # Create mock module
    mock_clerk_module = MagicMock()
    mock_clerk_module.ClerkAuthMiddleware = MockClerkAuthMiddleware
    mock_clerk_module._PUBLIC_PATHS_SET = frozenset()
    
    with patch.dict(sys.modules, {'backend.api.clerk_auth': mock_clerk_module}):
        yield mock_clerk_module

@pytest.fixture
def client():
    """Sync TestClient for API tests with mock Clerk auth bypass."""
    # Import app inside fixture to ensure it uses patched modules
    from backend.api.main import app
    with TestClient(app) as c:
        yield c

@pytest.fixture
def auth_headers():
    """Auth headers for authenticated requests."""
    return {"Authorization": "Bearer mock-token"}
