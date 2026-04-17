import pytest
from unittest.mock import AsyncMock
import unittest.mock as mock
from backend.models.campaign.nodes.generator import campaign_generator
from backend.models.campaign.state import CampaignState

@pytest.mark.asyncio
async def test_campaign_generator_demo_mode():
    state = {
        "business_type": "jewelry",
        "city": "jaipur",
        "festival": "diwali",
        "language": "hindi",
        "is_demo_mode": False
    }
    
    # Force demo mode
    with mock.patch.dict("os.environ", {"DEMO_MODE": "true"}):
        result = await campaign_generator(state)
        assert result["is_demo_mode"] is True
        assert "campaign_draft" in result
        assert "🪔" in result["campaign_draft"]["whatsapp_text"]

@pytest.mark.asyncio
async def test_campaign_generator_llm_failure_mapping():
    state = {
        "business_type": "electronics",
        "city": "delhi",
        "festival": "holi",
        "language": "english",
        "is_demo_mode": False
    }
    
    # Mock budget manager to allowed but LLM to fail
    with mock.patch("backend.models.campaign.nodes.generator.get_budget_manager") as mock_budget:
        mock_budget.return_value.check_and_increment.return_value = True
        with mock.patch("backend.models.campaign.nodes.generator._generate_with_llm") as mock_gen:
            mock_gen.return_value = None # Failure
            
            result = await campaign_generator(state)
            assert result["is_demo_mode"] is True # Should fall back to emergency mock
            assert "Holi" in result["campaign_draft"]["whatsapp_text"]
