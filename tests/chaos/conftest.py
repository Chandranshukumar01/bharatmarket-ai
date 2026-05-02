"""Chaos test configuration and fixtures."""

import os

# Set TEST_MODE before any backend imports (same pattern as golden_paths)
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

import pytest
from fastapi.testclient import TestClient

# Reuse infrastructure fixtures
from tests.unit.infrastructure.db_isolation import db_session, isolated_db_engine
from tests.e2e.golden_paths.conftest import golden_path_client


@pytest.fixture
def client():
    """Create a test client for chaos tests."""
    from backend.api.main import app

    return TestClient(app)


@pytest.fixture
def auth_headers():
    """Return auth headers for chaos tests."""
    return {"x-test-token": "test", "Authorization": "Bearer test"}


__all__ = [
    "db_session",
    "isolated_db_engine",
    "golden_path_client",
    "client",
    "auth_headers",
]
