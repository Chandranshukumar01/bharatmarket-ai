import os
import pytest

# 2026 FIX: Use async_client fixture instead of sync TestClient
# This eliminates event loop conflicts with pytest-asyncio strict mode


def _headers():
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}


@pytest.mark.asyncio
async def test_rejects_oversized_body_413(async_client):
    big_payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "padding": "x" * (1024 * 1024 + 100),
    }

    r = await async_client.post(
        "/api/v1/campaigns/generate", json=big_payload, headers=_headers()
    )
    assert r.status_code == 413


@pytest.mark.asyncio
async def test_rejects_too_many_languages_422(async_client):
    payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi", "english", "gujarati", "tamil", "marwari"],
        "channels": ["whatsapp"],
    }

    r = await async_client.post(
        "/api/v1/campaigns/generate", json=payload, headers=_headers()
    )
    assert r.status_code == 422
