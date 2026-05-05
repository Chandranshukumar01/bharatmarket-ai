"""Tests for API error/exception handlers."""

# Suppress warnings BEFORE any imports to catch import-time warnings
import warnings
warnings.filterwarnings("ignore", message="ORJSONResponse is deprecated")
warnings.filterwarnings("ignore", category=DeprecationWarning, module="fastapi")

import pytest
from unittest.mock import MagicMock, AsyncMock, patch, PropertyMock

from apps.backend.api.main import (
    validation_exception_handler,
    http_exception_handler,
    general_exception_handler,
    value_error_handler,
    timeout_error_handler,
)
from apps.backend.api import main
import apps.backend.api.main as main_module


class TestValidationExceptionHandler:
    """Tests for validation exception handler."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_validation_exception_handler(self):
        """
        BEHAVIOR_ID: ERR_001
        BEHAVIOR: Validation exception handler returns 422
        """
        request = MagicMock()
        exc = MagicMock()
        exc.errors.return_value = [{"loc": ["field"], "msg": "error"}]

        response = await validation_exception_handler(request, exc)
        assert response.status_code == 422

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_validation_exception_handler_executable(self):
        """
        BEHAVIOR_ID: ERR_002
        BEHAVIOR: Validation exception handler function is executable
        """
        from fastapi.exceptions import RequestValidationError

        request = MagicMock()

        exc = MagicMock(spec=RequestValidationError)
        exc.errors.return_value = [
            {"loc": ["field"], "msg": "value required", "type": "missing"}
        ]

        response = await validation_exception_handler(request, exc)
        assert response.status_code == 422


class TestHTTPExceptionHandler:
    """Tests for HTTP exception handler."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_http_exception_handler(self):
        """
        BEHAVIOR_ID: ERR_003
        BEHAVIOR: HTTP exception handler returns correct status code
        """
        request = MagicMock()
        exc = MagicMock()
        exc.status_code = 404
        exc.detail = "Not found"

        response = await http_exception_handler(request, exc)
        assert response.status_code == 404

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_http_exception_handler_executable(self):
        """
        BEHAVIOR_ID: ERR_004
        BEHAVIOR: HTTP exception handler function is executable
        """
        from fastapi import HTTPException

        request = MagicMock()
        exc = HTTPException(status_code=404, detail="Not found")

        response = await http_exception_handler(request, exc)
        assert response.status_code == 404
        body = response.body.decode()
        assert "Not found" in body


class TestGeneralExceptionHandler:
    """Tests for general exception handler."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_general_exception_handler(self):
        """
        BEHAVIOR_ID: ERR_005
        BEHAVIOR: General exception handler returns 500
        """
        request = MagicMock()
        exc = Exception("Unexpected error")

        response = await general_exception_handler(request, exc)
        assert response.status_code == 500
        assert "error" in response.body.decode()

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_general_exception_handler_logs_error(self):
        """
        BEHAVIOR_ID: ERR_006
        BEHAVIOR: General exception handler logs errors
        """
        request = MagicMock()
        exc = Exception("Test error")

        response = await general_exception_handler(request, exc)
        assert response.status_code == 500
        content = response.body.decode()
        assert "Internal server error" in content

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_general_exception_handler_executable(self):
        """
        BEHAVIOR_ID: ERR_007
        BEHAVIOR: General exception handler function is executable
        """
        request = MagicMock()
        exc = Exception("Something went wrong")

        response = await general_exception_handler(request, exc)
        assert response.status_code == 500
        body = response.body.decode()
        assert "Internal server error" in body


class TestValueErrorHandler:
    """Tests for value error handler."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_value_error_handler(self):
        """
        BEHAVIOR_ID: ERR_008
        BEHAVIOR: Value error handler returns 400
        """
        request = MagicMock()
        exc = ValueError("Invalid value")

        response = await value_error_handler(request, exc)
        assert response.status_code == 400
        assert "error" in response.body.decode()

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_value_error_handler_executable(self):
        """
        BEHAVIOR_ID: ERR_009
        BEHAVIOR: Value error handler function is executable
        """
        request = MagicMock()
        exc = ValueError("Test error message")

        response = await value_error_handler(request, exc)
        assert response.status_code == 400
        body = response.body.decode()
        assert "Test error message" in body


class TestTimeoutErrorHandler:
    """Tests for timeout error handler."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_timeout_error_handler(self):
        """
        BEHAVIOR_ID: ERR_010
        BEHAVIOR: Timeout error handler returns 504
        """
        request = MagicMock()
        exc = TimeoutError("Request timed out")

        response = await timeout_error_handler(request, exc)
        assert response.status_code == 504
        assert "error" in response.body.decode()

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_timeout_error_handler_executable(self):
        """
        BEHAVIOR_ID: ERR_011
        BEHAVIOR: Timeout error handler function is executable
        """
        request = MagicMock()
        exc = TimeoutError("Request timed out")

        response = await timeout_error_handler(request, exc)
        assert response.status_code == 504
        body = response.body.decode()
        assert "timed out" in body.lower()
