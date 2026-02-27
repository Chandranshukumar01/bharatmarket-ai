"""Test configuration and fixtures for BharatMarket AI."""

import pytest
from fastapi.testclient import TestClient
from backend.api.main import app


@pytest.fixture
def client():
    """FastAPI test client fixture."""
    return TestClient(app)


@pytest.fixture
def api_prefix():
    """API version prefix."""
    return "/api/v1"
