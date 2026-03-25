import os

from fastapi.testclient import TestClient

# from backend.api.main import app -> Removed global import
# client = TestClient(app) -> Removed global client

def _headers():
    # Helper for headers if needed, though TEST_MODE should bypass auth
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}



def test_root_ok(client):
    r = client.get("/", headers=_headers())
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "running"


def test_health_ok(client):
    r = client.get("/health", headers=_headers())
    # 200 is healthy, 503 is degraded (e.g. Postgres down)
    assert r.status_code in [200, 503]
    data = r.json()
    # Handle both response structures
    if "status" in data:
        assert data["status"] in ["healthy", "degraded", "unhealthy"]
    elif "detail" in data:
        assert data["detail"]["status"] in ["healthy", "degraded", "unhealthy"]


def test_metrics_ok(client):
    r = client.get("/metrics", headers=_headers())
    assert r.status_code == 200




