import pytest
from fastapi.testclient import TestClient
from backend.api.main import app

client = TestClient(app)

def test_api_health_basic():
    """Smoke test to ensure the API is physically accepting requests."""
    # 2026 FIX: Use fail_on_degraded=false for test env (no Postgres/Redis)
    response = client.get("/api/v1/health/ready?fail_on_degraded=false")
    assert response.status_code == 200
    # Status can be "healthy", "degraded", or "unhealthy" depending on services
    assert response.json().get("status") in ["healthy", "degraded", "unhealthy"]

def test_imports_basic():
    """Ensure critical modules import and have expected exports."""
    from backend.services.campaign_critic import CampaignCritic
    from backend.services.auto_optimizer import AutoOptimizer
    from backend.utils.async_singleflight import AsyncSingleflight
    
    # Verify key classes are importable and callable
    assert callable(CampaignCritic)
    assert callable(AutoOptimizer)
    assert callable(AsyncSingleflight)
