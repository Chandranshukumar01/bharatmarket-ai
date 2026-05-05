import pytest
import pytest_asyncio
import uuid
from apps.backend.services.db import get_async_session
from apps.backend.services.db_models import Business, Customer
from datetime import datetime, timedelta

# 2026 FIX: Removed TestClient import - using async_client fixture instead


@pytest_asyncio.fixture(autouse=True)
async def setup_test_data():
    """Ensure a test business and customer exist."""
    async with get_async_session() as session:
        if session:
            # 1. Test Business
            biz_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
            biz = await session.get(Business, biz_id)
            if not biz:
                session.add(Business(id=biz_id, name="Test Optimization Biz"))

            # 2. Test Customer
            cust_id = uuid.UUID("00000000-0000-0000-0000-000000000002")
            cust = await session.get(Customer, cust_id)
            if not cust:
                session.add(
                    Customer(
                        id=cust_id,
                        business_id=biz_id,
                        name="Optimization Test User",
                        total_orders=5,
                        total_revenue=5000.0,
                        avg_order_value=1000.0,
                        last_order_at=datetime.utcnow() - timedelta(days=10),
                    )
                )
            await session.commit()


@pytest.mark.asyncio
async def test_ltv_prediction_endpoint(async_client):
    cust_id = "00000000-0000-0000-0000-000000000002"
    response = await async_client.get(f"/api/v1/optimize/ltv/{cust_id}")
    assert response.status_code == 200
    data = response.json()
    assert "predicted_90d_spend" in data
    assert "confidence_score" in data


@pytest.mark.asyncio
async def test_pricing_recommendation_endpoint(async_client):
    response = await async_client.get(
        "/api/v1/optimize/pricing/recommend?segment_name=Champions"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "exclusivity"


@pytest.mark.asyncio
async def test_send_time_recommendation_endpoint(async_client):
    cust_id = "00000000-0000-0000-0000-000000000002"
    response = await async_client.get(f"/api/v1/optimize/send-time/{cust_id}")
    assert response.status_code == 200
    data = response.json()
    assert "optimal_hour" in data


@pytest.mark.asyncio
async def test_churn_at_risk_endpoint(async_client):
    response = await async_client.get("/api/v1/optimize/churn/at-risk")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
