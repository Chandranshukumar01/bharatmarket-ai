"""Unit tests for developer.py SDK generation security."""

import pytest

# Mark all tests in this file as unit tests
pytestmark = [pytest.mark.unit, pytest.mark.security]

from fastapi.testclient import TestClient
from fastapi import FastAPI
from backend.api.routes.developer import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)

def test_sdk_generation_sanitizes_api_key():
    """Test that malicious API keys are sanitized during code generation."""
    malicious_key = 'valid_key"; process.exit(1); //'
    
    response = client.post(
        "/sdk",
        json={
            "language": "javascript",
            "api_key": malicious_key
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # The key should be stripped of special characters
    assert "process.exit" not in data["code"]
    assert "valid_key" in data["code"]
    # The actual output should be 'valid_keyprocessexit1' due to regex stripping non-alphanumeric chars
    assert "valid_keyprocessexit1" in data["code"]

def test_sdk_generation_valid_api_key():
    """Test standard API key substitution works correctly."""
    valid_key = "bm_test_abc123_xyz-890"
    
    response = client.post(
        "/sdk",
        json={
            "language": "python",
            "api_key": valid_key
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Python template uses "your_api_key_here" originally
    assert valid_key in data["code"]
    assert "your_api_key_here" not in data["code"]
