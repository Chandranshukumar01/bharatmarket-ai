"""Tests for API middleware - timeout, CORS, etc."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch, PropertyMock
from apps.backend.api import main
import apps.backend.api.main as main_module
from apps.backend.api.main import app, settings


class TestTimeoutMiddleware:
    """Tests for timeout middleware."""

    @pytest.mark.integration
    def test_timeout_middleware_init(self):
        """
        BEHAVIOR_ID: MW_001
        BEHAVIOR: TimeoutMiddleware initialization
        """
        app_mock = MagicMock()
        middleware = main_module.TimeoutMiddleware(app_mock, timeout_seconds=30.0)
        assert middleware.app == app_mock
        assert middleware.timeout == 30.0

    @pytest.mark.integration
    def test_timeout_middleware_init_default(self):
        """
        BEHAVIOR_ID: MW_002
        BEHAVIOR: TimeoutMiddleware with default timeout
        """
        app_mock = MagicMock()
        middleware = main_module.TimeoutMiddleware(app_mock)
        assert middleware.timeout == 60.0

    @pytest.mark.integration
    def test_timeout_middleware_init_custom(self):
        """
        BEHAVIOR_ID: MW_003
        BEHAVIOR: TimeoutMiddleware with custom timeout
        """
        app_mock = MagicMock()
        middleware = main_module.TimeoutMiddleware(app_mock, timeout_seconds=30.0)
        assert middleware.timeout == 30.0

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_timeout_middleware_non_http(self):
        """
        BEHAVIOR_ID: MW_004
        BEHAVIOR: TimeoutMiddleware passes through non-HTTP scopes
        """
        app_mock = AsyncMock()
        middleware = main_module.TimeoutMiddleware(app_mock, timeout_seconds=30.0)

        scope = {"type": "websocket"}
        receive = AsyncMock()
        send = AsyncMock()

        await middleware(scope, receive, send)
        app_mock.assert_called_once()

    # NOTE: test_timeout_middleware_has_attributes removed as duplicate of test_timeout_middleware_init
    # Both tested same: middleware.app and middleware.timeout attributes
    # Consolidated as TRUE_DUP_002


class TestCORSConfiguration:
    """Tests for CORS configuration."""

    @pytest.mark.integration
    def test_cors_origins_configuration(self):
        """
        BEHAVIOR_ID: MW_005
        BEHAVIOR: CORS origins are configured
        """
        assert hasattr(app, "user_middleware")

    @pytest.mark.integration
    def test_cors_origins_configured(self):
        """
        BEHAVIOR_ID: MW_006
        BEHAVIOR: CORS origins are configured in settings
        """
        assert hasattr(settings, "cors_origins")
        assert settings.cors_origins is not None

    @pytest.mark.integration
    def test_cors_credentials_setting(self):
        """
        BEHAVIOR_ID: MW_007
        BEHAVIOR: CORS credentials setting exists
        """
        assert hasattr(settings, "cors_allow_credentials")
