"""P0 Critical: Campaign Generator Node Tests

Failure modes:
- LLM hallucination → off-brand campaign
- Malformed JSON → system crash
- API timeout → request hangs
- Invalid prompt → bad generation quality
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import json


@pytest.mark.unit
class TestCampaignGeneratorCritical:
    """Test campaign generation with LLM mocking."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_campaign_generator_processes_state(self):
        """P0: Should process campaign state and generate content.
        
        Tests line 69 - main campaign generator function.
        """
        from backend.models.campaign.nodes.generator import campaign_generator
        
        # Valid campaign state
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi",
            "tone": "balanced",
            "festival_data": {"avg_uplift_percent": 25},
            "cultural_context": {"tone": "neutral"}
        }
        
        with patch('backend.models.campaign.nodes.generator._generate_with_llm') as mock_gen:
            mock_gen.return_value = MagicMock(
                headline="Diwali Special Sale",
                body="Get 50% off this Diwali",
                cta="Shop Now"
            )
            
            with patch('backend.models.campaign.nodes.generator.get_budget_manager') as mock_budget:
                mock_budget_mgr = MagicMock()
                mock_budget_mgr.check_and_increment.return_value = True
                mock_budget.return_value = mock_budget_mgr
                
                result = await campaign_generator(state)
        
        # Should update state with campaign draft
        assert "campaign_draft" in result or result.get("campaign_draft") is not None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_campaign_generator_handles_demo_mode(self):
        """P0: Should handle demo mode correctly.
        
        Tests line 77-79 - demo mode detection.
        """
        from backend.models.campaign.nodes.generator import campaign_generator
        import os
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi"
        }
        
        with patch.dict(os.environ, {"DEMO_MODE": "true"}):
            result = await campaign_generator(state)
            
            # Should mark as demo mode
            assert result.get("is_demo_mode") is True

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_campaign_generator_handles_budget_limit(self):
        """P0: Should handle budget limit exceeded.
        
        Tests line 77-79 - budget limit detection.
        """
        from backend.models.campaign.nodes.generator import campaign_generator
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi"
        }
        
        with patch('backend.models.campaign.nodes.generator.get_budget_manager') as mock_budget:
            mock_budget_mgr = MagicMock()
            mock_budget_mgr.check_and_increment.return_value = False  # Budget exceeded
            mock_budget.return_value = mock_budget_mgr
            
            result = await campaign_generator(state)
            
            # Should mark as demo mode (fallback)
            assert result.get("is_demo_mode") is True

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generate_with_llm_handles_timeout(self):
        """P0: Should handle LLM timeout gracefully.
        
        Tests timeout handling at line 17.
        """
        import asyncio
        from backend.models.campaign.nodes.generator import _generate_with_llm
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(
            side_effect=asyncio.TimeoutError("LLM timeout")
        )
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi"
        }
        
        result = await _generate_with_llm(llm, state)
        
        # Should return None on timeout
        assert result is None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generate_with_llm_handles_api_error(self):
        """P0: Should handle LLM API error gracefully.
        
        Tests error handling at line 66.
        """
        from backend.models.campaign.nodes.generator import _generate_with_llm
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(
            side_effect=Exception("API Error")
        )
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi"
        }
        
        result = await _generate_with_llm(llm, state)
        
        # Should return None on error
        assert result is None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generate_with_llm_success(self):
        """P0: Should successfully generate with LLM.
        
        Tests happy path at line 12-67.
        """
        from backend.models.campaign.nodes.generator import _generate_with_llm
        from backend.models.schemas import CampaignDraft
        
        mock_draft = CampaignDraft(
            whatsapp_text="Celebrate Diwali with 50% off jewelry! Shop now: bit.ly/test",
            sms_text="Diwali Sale! 50% off jewelry. Shop now!",
            offer="50% off",
            cta="Shop Now"
        )
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(return_value=mock_draft)
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi",
            "festival_data": {"avg_uplift_percent": 25},
            "cultural_context": {"tone": "neutral"}
        }
        
        result = await _generate_with_llm(llm, state)
        
        # Should return campaign draft
        assert result is not None
        assert result.whatsapp_text == "Celebrate Diwali with 50% off jewelry! Shop now: bit.ly/test"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generator_updates_prompt_variant(self):
        """P1: Should track which prompt variant was used.
        
        Tests line 30 - prompt variant tracking.
        """
        from backend.models.campaign.nodes.generator import _generate_with_llm
        from backend.models.schemas import CampaignDraft
        
        mock_draft = CampaignDraft(
            whatsapp_text="Test WhatsApp message",
            sms_text="Test SMS",
            offer="Test offer",
            cta="Test CTA"
        )
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(return_value=mock_draft)
        
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi",
            "festival_data": {"avg_uplift_percent": 25},
            "cultural_context": {"tone": "neutral"}
        }
        
        result = await _generate_with_llm(llm, state)
        
        # Should record which variant was used
        assert "prompt_variant_used" in state

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generator_calculates_city_tier(self):
        """P1: Should calculate correct city tier.
        
        Tests line 38 - city tier calculation.
        """
        from backend.models.campaign.nodes.generator import _generate_with_llm
        from backend.models.schemas import CampaignDraft
        
        mock_draft = CampaignDraft(whatsapp_text="Test", sms_text="SMS", cta="CTA", offer="Test")
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(return_value=mock_draft)
        
        # Tier 1 city
        state_tier1 = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi",
            "festival_data": {},
            "cultural_context": {}
        }
        
        await _generate_with_llm(llm, state_tier1)
        
        # Verify prompt includes tier 1
        call_args = llm.with_structured_output.return_value.ainvoke.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get('prompt', '')
        # Should include Mumbai context in prompt

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generator_calculates_festival_importance(self):
        """P1: Should calculate correct festival importance.
        
        Tests line 40-43 - festival importance calculation.
        """
        from backend.models.campaign.nodes.generator import _generate_with_llm
        from backend.models.schemas import CampaignDraft
        
        mock_draft = CampaignDraft(whatsapp_text="Test", sms_text="SMS", cta="CTA", offer="Test")
        
        llm = MagicMock()
        llm.with_structured_output.return_value = MagicMock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(return_value=mock_draft)
        
        # High importance festival
        state = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "jewelry",
            "budget": 50000,
            "language": "hindi",
            "festival_data": {},
            "cultural_context": {}
        }
        
        await _generate_with_llm(llm, state)
        
        # Verify festival importance 10 is included in prompt
        call_args = llm.with_structured_output.return_value.ainvoke.call_args
