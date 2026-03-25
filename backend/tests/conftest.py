# Force-mock missing optional dependencies to allow collection without installation
import sys
from unittest.mock import MagicMock
sys.modules["langgraph_checkpoint_postgres"] = MagicMock()
sys.modules["langgraph.checkpoint.postgres"] = MagicMock()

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
