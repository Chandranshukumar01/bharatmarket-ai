import unittest.mock as mock

def test_ping(client):
    """Test ping endpoint."""
    response = client.get("/ping")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_liveness(client):
    """Test liveness probe."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"

def test_readiness_healthy(client):
    """Test readiness probe with mocked healthy dependencies."""
    with mock.patch("backend.api.main._check_redis", return_value="ok"), \
         mock.patch("backend.api.main._check_neo4j", return_value="ok"), \
         mock.patch("backend.api.main._check_postgres", return_value="ok"), \
         mock.patch("backend.services.lazy_loader.loader.health", return_value={"status": "healthy"}):
        
        response = client.get("/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["dependencies"]["postgres"] == "ok"

def test_readiness_unhealthy(client):
    """Test readiness probe with critical failure (Postgres down)."""
    with mock.patch("backend.api.main._check_redis", return_value="ok"), \
         mock.patch("backend.api.main._check_neo4j", return_value="ok"), \
         mock.patch("backend.api.main._check_postgres", return_value="error"):
        
        # Should return 503 as postgres is critical
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["error"]["status"] == "unhealthy"

def test_templates_endpoint(client):
    """Test campaign templates endpoint."""
    # Mock config loaders to avoid file IO dependencies
    with mock.patch("backend.api.routes.campaigns.templates.load_cities", return_value={"jaipur": {"region": "north"}}), \
         mock.patch("backend.api.routes.campaigns.templates.load_festivals", return_value={"diwali": {"date": "2026-11-01"}}):
        
        response = client.get("/api/v1/campaigns/templates/jaipur/diwali")
        assert response.status_code == 200
        data = response.json()
        assert data["city"] == "jaipur"
        assert "templates" in data
        assert len(data["templates"]) > 0
