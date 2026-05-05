"""Risk-based comprehensive tests for Campaign Evaluation.

Risk Score: 0.60 (Campaign quality evaluation)
Focus: Cultural safety scoring, expert comparison, normalization
"""

import pytest
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.campaign.evaluation import (
    cultural_safety_score,
    load_expert_campaigns,
    _normalize_key,
    _normalize_festival,
    _build_cultural_context,
)


# ============================================================================
# A. KEY NORMALIZATION (CRITICAL)
# ============================================================================

class TestKeyNormalization:
    """CRITICAL: Key normalization must be consistent."""

    def test_normalizes_to_lowercase(self):
        """
        BEHAVIOR_ID: EVAL_001
        BEHAVIOR: Keys must be normalized to lowercase.
        """
        assert _normalize_key("Mumbai") == "mumbai"
        assert _normalize_key("DIWALI") == "diwali"
        assert _normalize_key("Retail") == "retail"

    def test_evaluation_key_strips_whitespace(self):
        """
        BEHAVIOR_ID: EVAL_002
        BEHAVIOR: Must strip leading/trailing whitespace.
        """
        assert _normalize_key("  Mumbai  ") == "mumbai"
        assert _normalize_key("\tDiwali\n") == "diwali"

    def test_evaluation_key_handles_empty_string(self):
        """
        BEHAVIOR_ID: EVAL_003
        BEHAVIOR: Must handle empty string.
        """
        assert _normalize_key("") == ""
        assert _normalize_key(None) == ""


# ============================================================================
# B. FESTIVAL NORMALIZATION (CRITICAL)
# ============================================================================

class TestFestivalNormalization:
    """CRITICAL: Festival names must be normalized."""

    def test_extracts_base_festival_name(self):
        """
        BEHAVIOR_ID: EVAL_004
        BEHAVIOR: Must extract base festival name from variants.
        """
        assert _normalize_festival("diwali_2026") == "diwali"
        assert _normalize_festival("holi_spring") == "holi"

    def test_handles_simple_festival_names(self):
        """
        BEHAVIOR_ID: EVAL_005
        BEHAVIOR: Must handle simple festival names.
        """
        assert _normalize_festival("diwali") == "diwali"
        assert _normalize_festival("holi") == "holi"

    def test_normalize_festival_handles_empty_string(self):
        """
        BEHAVIOR_ID: EVAL_006
        BEHAVIOR: Must handle empty string.
        """
        assert _normalize_festival("") == ""


# ============================================================================
# C. CULTURAL CONTEXT BUILDING
# ============================================================================

class TestCulturalContextBuilding:
    """HIGH: Must build cultural context from city config."""

    def test_returns_context_dict(self):
        """
        BEHAVIOR_ID: EVAL_007
        BEHAVIOR: Must return dictionary with cultural context.
        """
        with patch("apps.backend.domain.campaign.evaluation.load_cities") as mock_load:
            mock_load.return_value = {
                "mumbai": {
                    "cultural_context": {
                        "communication_style": {
                            "tone": "friendly",
                            "formality": "informal",
                            "key_phrases": ["bhai", "yaar"],
                            "avoid": ["aggressive"],
                        },
                        "pricing_psychology": {
                            "preferred_endings": ["99", "49"],
                            "avoid": ["00"],
                        },
                        "color_preferences": {
                            "auspicious": ["red", "gold"],
                            "avoid": ["black"],
                        },
                        "timing_preferences": {
                            "best_times": ["evening"],
                        },
                    }
                }
            }
            
            context = _build_cultural_context("mumbai")
            
            assert isinstance(context, dict)
            assert context["tone"] == "friendly"
            assert context["formality"] == "informal"
            assert "bhai" in context["key_phrases"]

    def test_handles_missing_city(self):
        """
        BEHAVIOR_ID: EVAL_008
        BEHAVIOR: Must handle missing city gracefully.
        """
        with patch("apps.backend.domain.campaign.evaluation.load_cities") as mock_load:
            mock_load.return_value = {}
            
            context = _build_cultural_context("unknown_city")
            
            assert isinstance(context, dict)
            assert context["tone"] == ""

    def test_handles_missing_cultural_context(self):
        """
        BEHAVIOR_ID: EVAL_009
        BEHAVIOR: Must handle missing cultural context.
        """
        with patch("apps.backend.domain.campaign.evaluation.load_cities") as mock_load:
            mock_load.return_value = {"mumbai": {}}
            
            context = _build_cultural_context("mumbai")
            
            assert isinstance(context, dict)


# ============================================================================
# D. CULTURAL SAFETY SCORING
# ============================================================================

class TestCulturalSafetyScoring:
    """CRITICAL: Must evaluate cultural safety correctly."""

    def test_calls_evaluate_cultural_safety(self):
        """
        BEHAVIOR_ID: EVAL_010
        BEHAVIOR: Must call evaluate_cultural_safety with correct params.
        """
        with patch("apps.backend.domain.campaign.evaluation.evaluate_cultural_safety") as mock_eval:
            mock_eval.return_value = {"score": 0.85, "safe": True}
            
            with patch("apps.backend.domain.campaign.evaluation._build_cultural_context") as mock_build:
                mock_build.return_value = {"tone": "friendly"}
                
                result = cultural_safety_score(
                    text="Celebrate Diwali with us!",
                    city="mumbai",
                    cta="Shop Now",
                    offer="20% off",
                )
                
                mock_eval.assert_called_once()
                call_args = mock_eval.call_args
                assert call_args.kwargs["text"] == "Celebrate Diwali with us!"
                assert call_args.kwargs["cultural_context"] == {"tone": "friendly"}

    def test_returns_evaluation_result(self):
        """
        BEHAVIOR_ID: EVAL_011
        BEHAVIOR: Must return evaluation result.
        """
        with patch("apps.backend.domain.campaign.evaluation.evaluate_cultural_safety") as mock_eval:
            mock_eval.return_value = {"score": 0.85, "safe": True, "warnings": []}
            
            with patch("apps.backend.domain.campaign.evaluation._build_cultural_context"):
                result = cultural_safety_score(
                    text="Test content",
                    city="mumbai",
                )
                
                assert "score" in result
                assert result["score"] == 0.85


# ============================================================================
# E. EXPERT CAMPAIGN LOADING
# ============================================================================

class TestExpertCampaignLoading:
    """HIGH: Must load expert campaigns from ground truth."""

    def test_returns_list(self):
        """
        BEHAVIOR_ID: EVAL_012
        BEHAVIOR: Must return list of campaigns.
        """
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = False
            
            campaigns = load_expert_campaigns()
            
            assert isinstance(campaigns, list)

    def test_handles_missing_file(self):
        """
        BEHAVIOR_ID: EVAL_013
        BEHAVIOR: Must handle missing file gracefully.
        """
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = False
            
            campaigns = load_expert_campaigns()
            
            assert campaigns == []

    def test_parses_jsonl_lines(self):
        """
        BEHAVIOR_ID: EVAL_014
        BEHAVIOR: Must parse JSONL format.
        """
        mock_content = json.dumps({"id": "1", "text": "Campaign 1"}) + "\n" + \
                       json.dumps({"id": "2", "text": "Campaign 2"}) + "\n"
        
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = True
            mock_path.read_text.return_value = mock_content
            
            campaigns = load_expert_campaigns()
            
            assert len(campaigns) == 2
            assert campaigns[0]["id"] == "1"
            assert campaigns[1]["id"] == "2"

    def test_skips_invalid_json(self):
        """
        BEHAVIOR_ID: EVAL_015
        BEHAVIOR: Must skip invalid JSON lines.
        """
        mock_content = json.dumps({"id": "1", "text": "Valid"}) + "\n" + \
                       "invalid json\n" + \
                       json.dumps({"id": "2", "text": "Also valid"}) + "\n"
        
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = True
            mock_path.read_text.return_value = mock_content
            
            campaigns = load_expert_campaigns()
            
            assert len(campaigns) == 2

    def test_skips_empty_lines(self):
        """HIGH: Must skip empty lines."""
        mock_content = json.dumps({"id": "1"}) + "\n\n\n" + json.dumps({"id": "2"}) + "\n"
        
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = True
            mock_path.read_text.return_value = mock_content
            
            campaigns = load_expert_campaigns()
            
            assert len(campaigns) == 2


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_campaign_normalize_key_returns_string(self):
        """CRITICAL: _normalize_key must return string."""
        result = _normalize_key("Test")
        assert isinstance(result, str)

    def test_normalize_festival_returns_string(self):
        """CRITICAL: _normalize_festival must return string."""
        result = _normalize_festival("diwali_2026")
        assert isinstance(result, str)

    def test_build_context_returns_dict(self):
        """CRITICAL: _build_cultural_context must return dict."""
        with patch("apps.backend.domain.campaign.evaluation.load_cities") as mock_load:
            mock_load.return_value = {}
            
            result = _build_cultural_context("mumbai")
            assert isinstance(result, dict)

    def test_campaign_load_expert_campaigns_returns_list(self):
        """CRITICAL: load_expert_campaigns must return list."""
        with patch("apps.backend.domain.campaign.evaluation.DATA_PATH") as mock_path:
            mock_path.exists.return_value = False
            
            result = load_expert_campaigns()
            assert isinstance(result, list)
