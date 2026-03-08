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

    # Extend patch scope to mock the internal LLM generation step specifically,
    # leaving the rest of the LangGraph workflow intact.
    with patch(
        "backend.models.langgraph_workflow._generate_with_llm"
    ) as mock_generate_llm:
        
        from backend.models.schemas import CampaignDraft
        mock_generate_llm.return_value = CampaignDraft(
            whatsapp_text="Special Diwali Offer for Jaipur Jewelry!",
            sms_text="Diwali Sale is live!",
            offer="20% Off",
            cta="Buy Now",
            disclaimer="T&C Apply"
        )
        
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
            
            # Disable DEMO_MODE so it hits the real (mocked) LLM path rather than the hardcoded fallback
            os.environ["DEMO_MODE"] = "false"
            os.environ["TEST_MODE"] = "true"
            os.environ["GOOGLE_API_KEY"] = "fake_google_key"
            os.environ["OPENAI_API_KEY"] = "fake_openai_key"
            try:
                response = await client.post("/api/v1/campaigns/generate", json=payload)
            finally:
                if "TEST_MODE" in os.environ:
                    del os.environ["TEST_MODE"]
                if "DEMO_MODE" in os.environ:
                    del os.environ["DEMO_MODE"]
                if "GOOGLE_API_KEY" in os.environ:
                    del os.environ["GOOGLE_API_KEY"]
                if "OPENAI_API_KEY" in os.environ:
                    del os.environ["OPENAI_API_KEY"]
            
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
            mock_generate_llm.assert_called_once()
