"""Health endpoint tests for BharatMarket AI."""



def test_health_check(client):
    """Test health endpoint returns correct structure."""
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert "dependencies" in data
    assert data["dependencies"]["postgres"] == "ok"
    assert data["dependencies"]["redis"] == "ok"


def test_health_cache_endpoint(client):
    """Test cache stats endpoint."""
    response = client.get("/health/cache")
    assert response.status_code == 200

    data = response.json()
    assert "l1_hit_rate" in data
    assert "l2_hit_rate" in data
    assert "l3_hit_rate" in data


def test_templates_endpoint(client):
    """Test campaign templates endpoint."""
    response = client.get("/api/v1/campaigns/templates/jaipur/diwali")
    assert response.status_code == 200

    data = response.json()
    assert data["city"] == "jaipur"
    assert "templates" in data
    assert len(data["templates"]) > 0
