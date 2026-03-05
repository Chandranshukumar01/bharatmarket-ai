import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock
import os

@pytest.mark.asyncio
async def test_generate_campaign_flow():
    """
    Integration test for POST /api/v1/campaigns/generate
    Mocks:
      - LangGraph workflow (LLM)
      - Auth (API Key)
    """
    # Import app here to avoid global init before conftest runs
    from backend.api.main import app
    
    # Mock the heavy LLM/LangGraph call
    mock_result = {
        "draft": {
            "whatsapp_text": "Special Diwali Offer!",
            "sms_text": "Diwali Sale is live!",
        },
        "cultural_score": 0.95,
        "expected_roi": 5.0,
        "validation": {"checks": {"tone": True}, "warnings": []},
        "timeline": {"week_1": "planning"},
        "budget_allocation": {"whatsapp": 500}
    }

    # Extend patch scope to cover the request
    with patch(
        "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
        new_callable=AsyncMock
    ) as mock_agent:
        mock_agent.return_value = mock_result
        
        # Ensure TEST_MODE is respected
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Successful Campaign Generation
            payload = {
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 50000,
                "languages": ["hindi"],
                "channels": ["whatsapp"]
            }
            
            # Enable Test Mode Bypass
            os.environ["TEST_MODE"] = "true"
            try:
                response = await client.post("/api/v1/campaigns/generate", json=payload)
            finally:
                if "TEST_MODE" in os.environ:
                    del os.environ["TEST_MODE"]
            
            # Assertions
            if response.status_code == 401:
                pytest.fail(f"Auth failed: {response.text}")
            
            assert response.status_code == 200, f"Response: {response.text}"
            data = response.json()
            
            assert "campaign_plan" in data
            assert "templates" in data
            assert "cultural_validation" in data
            assert data["cultural_validation"]["score"] == 0.95
            
            # Verify Mock was called
            mock_agent.assert_called_once()
