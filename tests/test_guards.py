import os

from fastapi.testclient import TestClient

# from backend.api.main import app -> Removed global import
# client = TestClient(app) -> Removed global client

def _headers():
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}



def test_rejects_oversized_body_413(client):
    big_payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "padding": "x" * (1024 * 1024 + 100),
    }

    r = client.post("/api/v1/campaigns/generate", json=big_payload, headers=_headers())
    assert r.status_code == 413


def test_rejects_too_many_languages_422(client):
    payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi", "english", "gujarati", "tamil", "marwari"],
        "channels": ["whatsapp"],
    }

    r = client.post("/api/v1/campaigns/generate", json=payload, headers=_headers())
    assert r.status_code == 422
