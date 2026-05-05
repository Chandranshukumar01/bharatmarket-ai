"""
Contract Tests: Campaign Generation API
Phase 9: Golden Path Contracts
"""
import pytest
import httpx
import os
from unittest.mock import patch, AsyncMock

from apps.backend.api.main import app
from apps.backend.api.routes.campaigns.models import CampaignGenerationResponse

@pytest.mark.asyncio
async def test_campaign_generation_contract():
    """
    BEHAVIOR_ID: CONTRACT_001
    BEHAVIOR: Validates the request/response schema of the campaign generation endpoint
    """
    # Bypass Clerk authentication
    with patch.dict("os.environ", {"TEST_MODE": "true", "MOCK_AUTH": "true"}):
        # Mock app.state.engine which is normally set by lifespan
        app.state.engine = AsyncMock()
        # Mock all heavy/external downstream dependencies to test the contract boundary
        with patch("apps.backend.api.routes.campaigns.generate.generate_campaign_with_langgraph") as mock_langgraph, \
             patch("apps.backend.api.routes.campaigns.generate.record_campaign") as mock_record, \
             patch("apps.backend.api.routes.campaigns.generate.save_campaign_run") as mock_save, \
             patch("apps.backend.api.routes.campaigns.generate.get_email_service"), \
             patch("apps.backend.api.routes.campaigns.generate.get_whatsapp_service"), \
             patch("apps.backend.api.routes.campaigns.generate.get_webhook_service"), \
             patch("apps.backend.api.routes.campaigns.generate.get_search_service"), \
             patch("apps.backend.api.routes.campaigns.generate.record_campaign_node"):
            
            # Mock langgraph output to match what the internal logic expects
            mock_langgraph.return_value = {
                "draft": {
                    "whatsapp_text": "Happy Diwali! 20% off at our store.",
                    "sms_text": "Diwali Sale! Visit us today."
                },
                "cultural_score": 0.95,
                "expected_roi": 2.5,
                "validation": {
                    "checks": {"no_offensive_words": True},
                    "warnings": []
                },
                "timeline": {"start": "T-5 days"},
                "budget_allocation": {"whatsapp": 10000},
                "target_audience": "Local shoppers",
                "key_messaging": "Festive discounts"
            }
            
            mock_record.return_value = None
            mock_save.return_value = None

            request_payload = {
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
                "languages": ["hindi"],
                "channels": ["whatsapp", "sms"],
                "tone": "traditional"
            }

            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/api/v1/campaigns/generate", json=request_payload)

            # 1. Contract Validation: HTTP Status
            assert response.status_code == 200, f"Expected 200 OK, got {response.status_code} with {response.text}"
            
            # 2. Contract Validation: Parse against Response Model
            # This will raise ValidationError if the schema contract is broken
            data = response.json()
            validated_response = CampaignGenerationResponse(**data)
            
            # 3. Contract Validation: Deep Structure Checks
            assert "campaign_plan" in data
            assert "timeline" in data["campaign_plan"]
            assert "budget_allocation" in data["campaign_plan"]
            
            assert "templates" in data
            assert "whatsapp" in data["templates"]
            assert "hindi" in data["templates"]["whatsapp"]
            
            assert "cultural_validation" in data
            assert data["cultural_validation"]["score"] == 0.95
            
            assert "expected_roi" in data
            assert data["expected_roi"]["predicted"] == 2.5

@pytest.mark.asyncio
async def test_campaign_generation_contract_invalid_input():
    """
    BEHAVIOR_ID: CONTRACT_002
    BEHAVIOR: Validates API rejection of invalid schemas
    """
    invalid_payload = {
        "city": "", # Invalid: empty string
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": -500, # Invalid: negative budget
        "languages": ["hindi"]
    }

    with patch.dict("os.environ", {"TEST_MODE": "true", "MOCK_AUTH": "true"}):
        # Mock app.state.engine which is normally set by lifespan
        app.state.engine = AsyncMock()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/v1/campaigns/generate", json=invalid_payload)

    # Must return 422 Unprocessable Entity due to Pydantic validation
    assert response.status_code == 422
    data = response.json()
    assert "detail" in data
