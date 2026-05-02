import os
import pytest

# 2026 FIX: Use async_client fixture instead of sync TestClient
# This eliminates event loop conflicts with pytest-asyncio strict mode


def _headers():
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}


@pytest.mark.asyncio
async def test_compare_campaign_ok(async_client):
    payload = {
        "text": "धनतेरस पर सोने के सिक्कों पर 20% छूट! आज ही आकर परिवार के लिए शुभ खरीदारी करें।",
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "language": "hindi",
        "cta": "आज ही आएं",
        "offer": "20% छूट",
    }

    response = await async_client.post(
        "/api/v1/evaluation/compare", json=payload, headers=_headers()
    )
    assert response.status_code == 200
    data = response.json()
    assert "similarity_score" in data
    assert 0.0 <= data["similarity_score"] <= 1.0
    assert "best_match" in data
    assert "cultural_safety" in data
    assert "warnings" in data


@pytest.mark.asyncio
async def test_compare_campaign_invalid_city(async_client):
    payload = {
        "text": "Sample copy",
        "city": "unknown",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "language": "hindi",
    }

    response = await async_client.post(
        "/api/v1/evaluation/compare", json=payload, headers=_headers()
    )
    assert response.status_code == 400
