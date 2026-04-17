import pytest
import os

@pytest.mark.asyncio
async def test_campaign_generate_route_with_auth(async_client):
    """Test campaign generate route using async_client fixture for proper engine setup."""
    response = await async_client.post(
        "/api/v1/campaigns/generate",
        json={
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali",
            "budget": 50000,
            "languages": ["hindi"]
        },
    )
    print(f"Status: {response.status_code}")
    print(f"Body: {response.text}")
    # Should not be 404 (route exists) or 401 (auth bypass works)
    assert response.status_code not in [401, 404]
