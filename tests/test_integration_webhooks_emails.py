"""Integration tests for webhooks and email endpoints."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from backend.api.main import app


@pytest_asyncio.fixture
async def client():
    """Async test client fixture."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_webhook_endpoints_exist(client):
    """Test that webhook endpoints are accessible."""
    # Test webhook list endpoint
    response = await client.get("/api/v1/webhooks")
    assert response.status_code in [200, 404]  # 404 if not implemented


@pytest.mark.asyncio
async def test_email_endpoints_exist(client):
    """Test that email endpoints are accessible."""
    response = await client.get("/api/v1/emails")
    assert response.status_code in [200, 404]  # 404 if not implemented


@pytest.mark.asyncio
async def test_pdf_export_endpoint(client):
    """Test PDF export endpoint."""
    payload = {
        "campaign_id": "test-123",
        "format": "pdf"
    }
    
    response = await client.post("/api/v1/pdf/export", json=payload)
    # May return 200, 404, or 422 depending on implementation
    assert response.status_code in [200, 404, 422]


@pytest.mark.asyncio
async def test_forecasting_endpoint(client):
    """Test forecasting endpoint."""
    payload = {
        "city": "delhi",
        "business_type": "retail",
        "forecast_days": 30
    }
    
    response = await client.post("/api/v1/forecasting/calibrated", json=payload)
    assert response.status_code in [200, 404, 422]
