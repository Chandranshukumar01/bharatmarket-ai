import pytest
import pytest_asyncio
import uuid
import asyncio
from backend.services.db import get_async_session
from backend.services.db_models import Business

# 2026 FIX: Removed TestClient import - using async_client fixture instead

@pytest_asyncio.fixture(autouse=True)
async def setup_default_business():
    """Ensure the default business ID exists in the database for tests."""
    async with get_async_session() as session:
        if session:
            default_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
            # Check if exists
            biz = await session.get(Business, default_id)
            if not biz:
                session.add(Business(id=default_id, name="Test Business"))
                await session.commit()

@pytest.mark.asyncio
async def test_auto_segment_endpoint(async_client):
    """Test that the auto-segment endpoint returns the default segments."""
    # Note: This might return 0 customers but should return the list of segments
    response = await async_client.post("/api/v1/segments/auto", json={"force_recalculation": True})
    assert response.status_code == 200
    segments = response.json()
    assert isinstance(segments, list)
    assert len(segments) > 0
    # Check for some default segment names
    names = [s["name"] for s in segments]
    assert "Champions" in names
    assert "Loyal Customers" in names

@pytest.mark.asyncio
async def test_list_segments(async_client):
    """Test listing segments."""
    response = await async_client.get("/api/v1/segments/")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

@pytest.mark.asyncio
async def test_create_manual_segment(async_client):
    """Test creating a manual segment."""
    segment_data = {
        "name": "High Potential",
        "description": "Custom segment for testing",
        "criteria": {
            "total_orders_min": 2,
            "avg_order_value_min": 500.0
        }
    }
    response = await async_client.post("/api/v1/segments/", json=segment_data)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "High Potential"
    assert data["segment_type"] == "manual"
    assert data["criteria"]["total_orders_min"] == 2

@pytest.mark.integration
@pytest.mark.skip(reason="Real DB session required")
@pytest.mark.asyncio
async def test_get_segment_404(async_client):
    """Test getting a non-existent segment."""
    fake_id = str(uuid.uuid4())
    response = await async_client.get(f"/api/v1/segments/{fake_id}")
    assert response.status_code == 404
