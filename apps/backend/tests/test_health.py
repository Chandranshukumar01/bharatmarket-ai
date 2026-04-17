import unittest.mock as mock

async def test_ping(async_client):
    """Test ping endpoint."""
    # 2026 Fix: Use trailing slash to avoid 307 redirect
    response = await async_client.get("/ping/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"

async def test_liveness(async_client):
    """Test liveness probe."""
    response = await async_client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"

async def test_readiness_healthy(async_client):
    """Test readiness probe with mocked healthy dependencies."""
    with mock.patch("backend.api.main._check_redis", return_value="ok"), \
         mock.patch("backend.api.main._check_neo4j", return_value="ok"), \
         mock.patch("backend.api.main._check_postgres", return_value="ok"), \
         mock.patch("backend.services.lazy_loader.loader.health", return_value={"status": "healthy"}):
        
        response = await async_client.get("/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["dependencies"]["postgres"] == "ok"

async def test_readiness_unhealthy(async_client):
    """Test readiness probe with critical failure (Postgres down)."""
    with mock.patch("backend.api.main._check_redis", return_value="ok"), \
         mock.patch("backend.api.main._check_neo4j", return_value="ok"), \
         mock.patch("backend.api.main._check_postgres", return_value="error"):
        
        # Should return 503 as postgres is critical
        response = await async_client.get("/health/ready")
        assert response.status_code == 503
        # 2026 Fix: Detail is the wrapper for HTTPException dict
        assert response.json()["detail"]["status"] == "unhealthy"

async def test_templates_endpoint(async_client):
    """Test campaign templates endpoint."""
    # Mock config loaders to avoid file IO dependencies
    with mock.patch("backend.api.routes.campaigns.templates.load_cities", return_value={"jaipur": {"region": "north"}}), \
         mock.patch("backend.api.routes.campaigns.templates.load_festivals", return_value={"diwali": {"date": "2026-11-01"}}):
        
        response = await async_client.get("/api/v1/campaigns/templates/jaipur/diwali")
        assert response.status_code == 200
        data = response.json()
        assert data["city"] == "jaipur"
        assert "templates" in data
        assert len(data["templates"]) > 0
