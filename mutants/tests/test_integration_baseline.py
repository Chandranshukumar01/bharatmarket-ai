import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
from backend.api.main import app

client = TestClient(app)


@pytest.fixture
def mock_campaign_services():
    """Mock external services used in campaign generation."""
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
    ) as mock_gen, patch(
        "backend.api.routes.campaigns.generate.record_campaign"
    ) as mock_record, patch(
        "backend.api.routes.campaigns.generate.record_campaign_node"
    ) as mock_graph, patch(
        "backend.api.routes.campaigns.generate.save_campaign_run"
    ) as mock_save, patch(
        "backend.api.routes.campaigns.generate.get_search_service"
    ) as mock_search, patch(
        "backend.api.routes.campaigns.generate.get_email_service"
    ) as mock_email, patch(
        "backend.api.routes.campaigns.generate.get_whatsapp_service"
    ) as mock_whatsapp, patch(
        "backend.api.routes.campaigns.generate.get_webhook_service"
    ) as mock_webhook:
        # Setup mock return value for langgraph
        mock_gen.return_value = {
            "message": "Test campaign message",
            "draft": {
                "whatsapp_text": "Test campaign message",
                "cta": "Click here",
                "offer": "10% off",
            },
            "cultural_score": 0.95,
            "validation": {"score": 0.95, "checks": {"appropriate": True}},
            "expected_roi": 3.5,
            "timeline": {"phase_1": "Setup"},
            "budget_allocation": {"whatsapp": 1000},
        }

        yield {
            "gen": mock_gen,
            "record": mock_record,
            "graph": mock_graph,
            "save": mock_save,
        }


def test_generate_campaign_success(mock_campaign_services):
    """Test successful campaign generation via API."""
    payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced",
    }

    response = client.post("/api/v1/campaigns/generate", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert "campaign_plan" in data
    assert "templates" in data
    assert data["cultural_validation"]["score"] == 0.95
    assert data["expected_roi"]["predicted"] == 3.5


def test_generate_campaign_validation_error():
    """Test validation error for invalid budget."""
    payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": -100,  # Invalid budget
        "languages": ["hindi"],
    }

    response = client.post("/api/v1/campaigns/generate", json=payload)
    assert response.status_code == 422  # Pydantic validation error


def test_developer_sdk_modular_route():
    """Test that the modularized developer SDK route is working."""
    payload = {"language": "python", "api_key": "test_key_123"}
    response = client.post("/developer/sdk", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["language"] == "python"
    assert "BharatMarketClient" in data["code"]
    assert "test_key_123" in data["code"]


def test_developer_playground_modular_route():
    """Test that the modularized developer playground route is working."""
    response = client.get("/developer/playground")
    assert response.status_code == 200
    data = response.json()
    assert "endpoints" in data
    assert len(data["endpoints"]) > 0
