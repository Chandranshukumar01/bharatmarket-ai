"""
Observability test fixtures.
"""

from unittest.mock import MagicMock

import pytest


@pytest.fixture
def mock_request():
    """Provide a mock HTTP request."""
    request = MagicMock()
    request.headers = {}
    request.url.path = "/api/test"
    request.method = "GET"
    request.client.host = "127.0.0.1"
    return request


@pytest.fixture
def mock_response():
    """Provide a mock HTTP response."""
    response = MagicMock()
    response.status_code = 200
    response.headers = {}
    return response


@pytest.fixture
def clean_profiling_manager():
    """Reset profiling manager singleton for clean tests."""
    from apps.backend.observability.profiling import ProfilingManager

    # Reset singleton state
    ProfilingManager._instance = None
    ProfilingManager._initialized = False

    yield ProfilingManager()

    # Cleanup after test
    ProfilingManager._instance = None
    ProfilingManager._initialized = False
