"""Mock Clerk authentication infrastructure for API tests.

This module provides a MockClerkMiddleware that bypasses all authentication
for test environments, allowing API tests to run without Clerk infrastructure.
"""

import contextlib
import sys
from typing import Any, Dict, Optional
from unittest.mock import MagicMock, patch


class MockClerkAuthMiddleware:
    """Mock Clerk middleware that allows all requests without validation.

    Injects a test user_id into request state for downstream handlers.
    """

    def __init__(
        self,
        app,
        public_paths: Optional[list[str]] = None,
        test_user_id: str = "test-user-123",
    ):
        self.app = app
        self.test_user_id = test_user_id
        self._public_paths = frozenset()

    async def __call__(self, scope: Dict[str, Any], receive, send) -> None:
        """ASGI entry point - bypass auth and inject test user."""
        scope.setdefault("state", {})["user_id"] = self.test_user_id
        return await self.app(scope, receive, send)


@contextlib.contextmanager
def mock_clerk_middleware(test_user_id: str = "test-user-123"):
    """Context manager to replace ClerkAuthMiddleware with mock for tests."""
    # Remove cached imports to ensure fresh import with mocks
    modules_to_remove = [k for k in sys.modules.keys() if k.startswith("backend.api")]
    for mod in modules_to_remove:
        del sys.modules[mod]

    def create_mock_middleware(app, **kwargs):
        return MockClerkAuthMiddleware(app, test_user_id=test_user_id)

    # Patch the middleware class in the module before any import
    with patch.dict(sys.modules, {"backend.api.clerk_auth": MagicMock()}):
        sys.modules[
            "backend.api.clerk_auth"
        ].ClerkAuthMiddleware = create_mock_middleware
        sys.modules["backend.api.clerk_auth"]._PUBLIC_PATHS_SET = frozenset()
        yield
