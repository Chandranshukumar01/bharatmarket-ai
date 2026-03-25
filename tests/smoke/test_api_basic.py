import pytest
from fastapi.testclient import TestClient
from backend.api.main import app

client = TestClient(app)

def test_api_health_basic():
    """Smoke test to ensure the API is physically accepting requests."""
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json().get("status") == "healthy"

def test_imports_basic():
    """Ensure no module-level syntax or circular import issues."""
    import backend.services.campaign_critic
    import backend.services.auto_optimizer
    import backend.utils.async_singleflight
    assert True
