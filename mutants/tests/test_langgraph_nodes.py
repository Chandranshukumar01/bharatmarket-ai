"""Unit tests for LangGraph campaign generation workflow nodes.

Tests the 5-node workflow: analyzer → adapter → generator → validator → finalizer
"""

import pytest
from unittest.mock import patch, MagicMock
from backend.models.campaign.nodes.analyzer import festival_analyzer
from backend.models.campaign.nodes.adapter import cultural_adapter
from backend.models.campaign.nodes.validator import cultural_validator, should_regenerate
from backend.models.campaign.nodes.finalizer import finalizer
from backend.models.campaign.state import CampaignState


class TestFestivalAnalyzer:
    """Test the analyzer node that extracts festival data."""

    def test_analyzer_basic(self):
        """Test analyzer with basic festival data."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 0,
            "prompt_variant_used": "",
        }
        
        result = festival_analyzer(state)
        
        assert "festival_data" in result
        # Festival data includes uplift info for diwali
        assert result["festival_data"]["avg_uplift_percent"] > 0
        # Note: iteration_count is incremented by LangGraph framework, not the node itself

    def test_analyzer_unknown_festival(self):
        """Test analyzer with unknown festival falls back gracefully."""
        state: CampaignState = {
            "city": "delhi",
            "festival": "unknown_festival",
            "business_type": "food",
            "budget": 10000,
            "language": "hindi",
            "tone": "balanced",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 0,
            "prompt_variant_used": "",
        }
        
        result = festival_analyzer(state)
        
        # Should have default/empty data, not crash
        assert "festival_data" in result
        assert result["festival_data"].get("avg_uplift_percent", 0) >= 0


class TestCulturalAdapter:
    """Test the adapter node that retrieves cultural context."""

    def test_adapter_basic(self):
        """Test adapter with known city."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 0,
            "prompt_variant_used": "",
        }
        
        result = cultural_adapter(state)
        
        assert "cultural_context" in result
        # Mumbai should have cultural context
        assert "tone" in result["cultural_context"]

    def test_adapter_unknown_city(self):
        """Test adapter with unknown city returns safe defaults."""
        state: CampaignState = {
            "city": "unknown_city",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 0,
            "prompt_variant_used": "",
        }
        
        result = cultural_adapter(state)
        
        # Should return empty context, not crash
        assert "cultural_context" in result
        assert isinstance(result["cultural_context"], dict)


class TestCulturalValidator:
    """Test the validator node that checks cultural appropriateness."""

    @patch("backend.models.campaign.nodes.validator.evaluate_cultural_safety")
    def test_validator_high_score(self, mock_evaluate):
        """Test validator with high cultural safety score."""
        mock_evaluate.return_value = {"score": 0.95, "issues": []}
        
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {"whatsapp_text": "Happy Diwali! Get 20% off"},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = cultural_validator(state)
        
        assert "validation_result" in result
        assert result["validation_result"]["score"] == 0.95
        mock_evaluate.assert_called_once()

    @patch("backend.models.campaign.nodes.validator.evaluate_cultural_safety")
    def test_validator_low_score(self, mock_evaluate):
        """Test validator with low cultural safety score."""
        mock_evaluate.return_value = {"score": 0.6, "issues": ["inappropriate_imagery"]}
        
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {"whatsapp_text": "Problematic content"},
            "validation_result": {},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = cultural_validator(state)
        
        assert result["validation_result"]["score"] == 0.6


class TestShouldRegenerate:
    """Test the conditional edge logic for regeneration decisions."""

    def test_should_regenerate_max_iterations(self):
        """Test that max iterations forces finalization."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {"score": 0.5},  # Low score but max iterations
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 3,  # Max reached
            "prompt_variant_used": "",
        }
        
        result = should_regenerate(state)
        
        assert result == "finalizer"

    def test_should_regenerate_low_score(self):
        """Test that low score triggers regeneration."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {"score": 0.7},  # Below 0.85 threshold
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = should_regenerate(state)
        
        assert result == "campaign_generator"

    def test_should_finalize_high_score(self):
        """Test that high score triggers finalization."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {"score": 0.9},  # Above 0.85 threshold
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = should_regenerate(state)
        
        assert result == "finalizer"

    def test_should_finalize_no_validation(self):
        """Test that missing validation defaults to finalizer."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},
            "validation_result": {},  # Empty
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = should_regenerate(state)
        
        assert result == "finalizer"


class TestFinalizer:
    """Test the finalizer node that packages output."""

    def test_finalizer_basic(self):
        """Test finalizer packages campaign correctly."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {"historical_roi": 2.5},
            "cultural_context": {},
            "campaign_draft": {"whatsapp_text": "Happy Diwali! Get 20% off"},
            "validation_result": {"score": 0.9},
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "variant_a",
        }
        
        result = finalizer(state)
        
        assert "final_campaign" in result
        final = result["final_campaign"]
        
        # Check all expected fields
        assert final["message"] == "Happy Diwali! Get 20% off"
        assert final["cultural_score"] == 0.9
        assert final["expected_roi"] == 2.5
        assert "budget_allocation" in final
        assert "timeline" in final
        
        # Budget allocation sums to total budget
        budget_sum = sum(final["budget_allocation"].values())
        assert budget_sum == pytest.approx(50000)

    def test_finalizer_demo_mode(self):
        """Test finalizer correctly propagates demo mode."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {"whatsapp_text": "Demo campaign"},
            "validation_result": {"score": 0.8},
            "final_campaign": {},
            "is_demo_mode": True,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = finalizer(state)
        
        assert result["final_campaign"]["is_demo_mode"] is True

    def test_finalizer_missing_data(self):
        """Test finalizer handles missing data gracefully."""
        state: CampaignState = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "promotional",
            "festival_data": {},
            "cultural_context": {},
            "campaign_draft": {},  # Empty draft
            "validation_result": {},  # Empty validation
            "final_campaign": {},
            "is_demo_mode": False,
            "graph_context": {},
            "similar_campaigns": [],
            "iteration_count": 1,
            "prompt_variant_used": "",
        }
        
        result = finalizer(state)
        
        # Should not crash, should provide defaults
        assert "final_campaign" in result
        assert result["final_campaign"]["message"] == ""  # Empty string, not crash
