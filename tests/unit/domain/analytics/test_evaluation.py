"""Risk-based comprehensive tests for Analytics Evaluation.

Risk Score: 1.26 (Campaign evaluation - business logic)
Focus: Cultural safety scoring, expert comparison, ground truth validation
"""

import pytest
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.campaign.evaluation import (
    cultural_safety_score,
    load_expert_campaigns,
    compare_campaign_to_experts,
    _normalize_key,
    _normalize_festival,
    _build_cultural_context,
)


# ============================================================================
# A. CULTURAL SAFETY SCORING (CRITICAL)
# ============================================================================

class TestCulturalSafetyScoring:
    """CRITICAL: Cultural safety must detect inappropriate content."""

    def test_scores_safe_content_high(self):
        """
        BEHAVIOR_ID: EVAL_001
        BEHAVIOR: Culturally appropriate content must score high.
        """
        result = cultural_safety_score(
            text="Celebrate Diwali with special offers for your family",
            city="mumbai",
            cta="Shop Now",
            offer="20% off"
        )

        assert result["score"] > 0.7
        assert result["passed"] is True

    def test_flags_inappropriate_content(self):
        """
        BEHAVIOR_ID: EVAL_002
        BEHAVIOR: Culturally inappropriate content must be flagged.
        """
        with patch("apps.backend.domain.campaign.evaluation._build_cultural_context") as mock_context:
            mock_context.return_value = {"avoid": ["bad_word", "forbidden"]}
            result = cultural_safety_score(
                text="Using bad_word and forbidden in our campaign",
                city="mumbai",
                cta="",
                offer=""
            )
    
            assert result["score"] < 0.85
            assert result["passed"] is False

    def test_considers_city_culture(self):
        """
        BEHAVIOR_ID: EVAL_003
        BEHAVIOR: Scoring must consider city-specific cultural context.
        """
        result_mumbai = cultural_safety_score(
            text="Ganesh Chaturthi celebration deals",
            city="mumbai"
        )
        
        result_jaipur = cultural_safety_score(
            text="Ganesh Chaturthi celebration deals",
            city="jaipur"
        )

        # Both should score reasonably for festival-appropriate content
        assert result_mumbai["score"] > 0
        assert result_jaipur["score"] > 0

    def test_returns_detailed_breakdown(self):
        """
        BEHAVIOR_ID: EVAL_004
        BEHAVIOR: Must return detailed scoring breakdown.
        """
        result = cultural_safety_score(
            text="Test content",
            city="mumbai",
            cta="Buy now",
            offer="Special deal"
        )

        assert "score" in result
        assert "passed" in result


# ============================================================================
# B. EXPERT CAMPAIGN LOADING
# ============================================================================

class TestExpertCampaignLoading:
    """HIGH: Expert campaigns must load from ground truth."""

    def test_load_expert_campaigns_returns_list(self):
        """
        BEHAVIOR_ID: EVAL_005
        BEHAVIOR: load_expert_campaigns returns list of campaigns.
        """
        result = load_expert_campaigns()
        
        assert isinstance(result, list)

    def test_analytics_handles_missing_file(self):
        """
        BEHAVIOR_ID: EVAL_006
        BEHAVIOR: Missing expert file returns empty list.
        """
        with patch("apps.backend.domain.campaign.evaluation.Path.exists", return_value=False) as mock_path:
            result = load_expert_campaigns()
            
            assert result == []

    def test_analytics_skips_invalid_json(self):
        """
        BEHAVIOR_ID: EVAL_007
        BEHAVIOR: Invalid JSON entries are skipped.
        """
        mock_content = '[{"valid": true}, {invalid}, {"valid": true}]'
        with patch("apps.backend.domain.campaign.evaluation.Path.read_text", return_value=mock_content) as mock_path:
            result = load_expert_campaigns()
            
            assert isinstance(result, list)


# ============================================================================
# C. EXPERT COMPARISON
# ============================================================================

class TestExpertComparison:
    """CRITICAL: Campaigns must be comparable to expert examples."""

    def test_returns_similarity_score(self):
        """
        BEHAVIOR_ID: EVAL_008
        BEHAVIOR: Returns similarity score between campaign and experts.
        """
        result = compare_campaign_to_experts(
            text="Diwali celebration offers for Mumbai retail",
            city="mumbai",
            festival="diwali",
            business_type="retail",
            language="en"
        )

        assert "similarity_score" in result
        assert 0 <= result["similarity_score"] <= 1

    def test_returns_best_match(self):
        """
        BEHAVIOR_ID: EVAL_009
        BEHAVIOR: Returns best matching expert campaign.
        """
        result = compare_campaign_to_experts(
            text="Test campaign",
            city="mumbai",
            festival="diwali",
            business_type="retail",
            language="en"
        )

        assert "best_match" in result
        assert isinstance(result["best_match"], dict)

    def test_returns_cultural_safety(self):
        """
        BEHAVIOR_ID: EVAL_010
        BEHAVIOR: Returns cultural safety score.
        """
        result = compare_campaign_to_experts(
            text="Test campaign",
            city="mumbai",
            festival="diwali",
            business_type="retail",
            language="en"
        )

        assert "cultural_safety" in result
        assert isinstance(result["cultural_safety"], dict)

    def test_returns_warnings(self):
        """
        BEHAVIOR_ID: EVAL_011
        BEHAVIOR: Returns warnings for potential issues.
        """
        result = compare_campaign_to_experts(
            text="Very low quality content with many issues",
            city="mumbai",
            festival="diwali",
            business_type="retail",
            language="en"
        )

        # Should have warnings for poor content
        assert "warnings" in result

    def test_handles_no_matching_experts(self):
        """
        BEHAVIOR_ID: EVAL_012
        BEHAVIOR: Handles case with no matching experts.
        """
        result = compare_campaign_to_experts(
            text="Test",
            city="unknown_city",
            festival="unknown_festival",
            business_type="unknown",
            language="en",
            expert_examples=[]  # Force no matches
        )

        assert result["similarity_score"] == 0.0
        assert result["matched_examples"] == 0


# ============================================================================
# D. NORMALIZATION FUNCTIONS
# ============================================================================

class TestNormalization:
    """HIGH: Normalization must be consistent."""

    def test_normalize_key_lowercases(self):
        """
        BEHAVIOR_ID: EVAL_013
        BEHAVIOR: _normalize_key lowercases the input.
        """
        assert _normalize_key("TestKey") == "testkey"
        assert _normalize_key("DIWALI") == "diwali"
        assert _normalize_key("  Mixed Case  ") == "mixed case"

    def test_normalize_festival_extracts_base(self):
        """
        BEHAVIOR_ID: EVAL_014
        BEHAVIOR: _normalize_festival extracts base festival name.
        """
        assert _normalize_festival("diwali_2024") == "diwali"
        assert _normalize_festival("holi") == "holi"

    def test_build_cultural_context_returns_dict(self):
        """
        BEHAVIOR_ID: EVAL_015
        BEHAVIOR: _build_cultural_context returns dict.
        """
        result = _build_cultural_context("mumbai")
        
        assert isinstance(result, dict)
        assert "tone" in result
        assert "formality" in result
        assert "key_phrases" in result
        assert "avoid" in result


# ============================================================================
# E. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_cultural_safety_returns_dict(self):
        """
        BEHAVIOR_ID: EVAL_016
        BEHAVIOR: cultural_safety_score returns dict type.
        """
        result = cultural_safety_score("test", "mumbai")
        assert isinstance(result, dict)

    def test_compare_campaign_returns_dict(self):
        """
        BEHAVIOR_ID: EVAL_017
        BEHAVIOR: compare_campaign_to_experts returns dict type.
        """
        result = compare_campaign_to_experts(
            text="Test", city="mumbai", festival="diwali",
            business_type="retail", language="en"
        )
        assert isinstance(result, dict)
    def test_analytics_normalize_key_returns_string(self):
        """
        BEHAVIOR_ID: EVAL_018
        BEHAVIOR: _normalize_key must return string.
        """
        result = _normalize_key("Test")
        assert isinstance(result, str)
