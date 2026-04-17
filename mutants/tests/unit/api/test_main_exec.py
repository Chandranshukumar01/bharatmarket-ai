"""Executable tests for backend.api.main - proper imports for coverage tracking."""

import pytest
from unittest.mock import MagicMock, patch


@pytest.mark.unit
@pytest.mark.asyncio
async def test_root_endpoint():
    """Execute root() function."""
    from backend.api.main import root

    result = await root()
    assert result["status"] == "running"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_liveness_probe():
    """Execute liveness_probe() function."""
    from backend.api.main import liveness_probe

    result = await liveness_probe()
    assert result["status"] == "alive"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_debug_echo():
    """Execute debug_echo() - patched for non-production."""
    from backend.api.main import debug_echo

    with patch("backend.api.main.settings") as mock_settings:
        mock_settings.is_production = False
        result = await debug_echo()
        assert result["msg"] == "ok"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_value_error_handler():
    """Execute value_error_handler()."""
    from backend.api.main import value_error_handler

    request = MagicMock()
    response = await value_error_handler(request, ValueError("test"))
    assert response.status_code == 400


@pytest.mark.unit
@pytest.mark.asyncio
async def test_timeout_error_handler():
    """Execute timeout_error_handler()."""
    from backend.api.main import timeout_error_handler

    request = MagicMock()
    response = await timeout_error_handler(request, TimeoutError("timeout"))
    assert response.status_code == 504


@pytest.mark.unit
@pytest.mark.asyncio
async def test_http_exception_handler():
    """Execute http_exception_handler()."""
    from backend.api.main import http_exception_handler
    from fastapi import HTTPException

    request = MagicMock()
    response = await http_exception_handler(
        request, HTTPException(status_code=404, detail="not found")
    )
    assert response.status_code == 404


@pytest.mark.unit
@pytest.mark.asyncio
async def test_general_exception_handler():
    """Execute general_exception_handler()."""
    from backend.api.main import general_exception_handler

    request = MagicMock()
    response = await general_exception_handler(request, Exception("error"))
    assert response.status_code == 500


@pytest.mark.unit
def test_get_app_settings():
    """Execute get_app_settings()."""
    from backend.api.main import get_app_settings

    result = get_app_settings()
    assert result is not None


@pytest.mark.unit
def test_app_exists():
    """Verify app object exists."""
    from backend.api.main import app

    assert app is not None


@pytest.mark.unit
def test_health_app_exists():
    """Verify health_app exists."""
    from backend.api.main import health_app

    assert health_app is not None


@pytest.mark.unit
def test_settings_exists():
    """Verify settings loaded."""
    from backend.api.main import settings

    assert settings is not None


@pytest.mark.unit
def test_timeout_middleware():
    """Create TimeoutMiddleware instance."""
    from backend.api.main import TimeoutMiddleware

    app = MagicMock()
    tm = TimeoutMiddleware(app, timeout_seconds=30)
    assert tm.timeout == 30
