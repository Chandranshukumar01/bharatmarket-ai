"""
Test configuration - sets environment variables BEFORE app import.
"""
import os
import pytest
from fastapi.testclient import TestClient

# Remove global setting of TEST_MODE
os.environ.setdefault("MAX_REQUEST_BODY_BYTES", "1048576")

@pytest.fixture(scope="module")
def client():
    # Set TEST_MODE only for tests using this fixture
    old_mode = os.environ.get("TEST_MODE")
    os.environ["TEST_MODE"] = "true"
    
    # Import app INSIDE the fixture to ensure env vars are set first
    from backend.api.main import app
    with TestClient(app) as c:
        yield c
    
    # Cleanup
    if old_mode is None:
        del os.environ["TEST_MODE"]
    else:
        os.environ["TEST_MODE"] = old_mode
