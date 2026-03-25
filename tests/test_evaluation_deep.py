"""Deep behavioral tests for Evaluation Service.

Coverage Goal: 90%+ for evaluation.py
"""

import pytest
import json
from pathlib import Path
from unittest.mock import patch, mock_open, MagicMock
from backend.services.evaluation import (
    _normalize_key,
    _normalize_festival,
    _build_cultural_context,
    cultural_safety_score,
    load_expert_campaigns,
    _matches_filters,
    compare_campaign_to_experts,
)


# =============================================================================
# Test Helper Functions
# =============================================================================

def test_normalize_key():
    """Test _normalize_key function (Line 15-16)."""
    assert _normalize_key("  TEST  ") == "test"
    assert _normalize_key("MixedCase") == "mixedcase"
    assert _normalize_key("") == ""
    assert _normalize_key(None) == ""


def test_normalize_festival():
    """Test _normalize_festival function (Line 19-21)."""
    assert _normalize_festival("Diwali_Celebration") == "diwali"
    assert _normalize_festival("  HOLI  ") == "holi"
    assert _normalize_festival("") == ""
    assert _normalize_festival(None) == ""


def test_normalize_festival_split():
    """Test _normalize_festival splits on underscore (Line 21)."""
    assert _normalize_festival("diwali_celebration") == "diwali"
    assert _normalize_festival("holi_festival_2024") == "holi"


# =============================================================================
# Test Cultural Context Building
# =============================================================================

def test_build_cultural_context():
    """Test _build_cultural_context (Lines 24-57)."""
    mock_cities = {
        "jaipur": {
            "cultural_context": {
                "communication_style": {
                    "tone": "formal",
                    "formality": "high",
                    "key_phrases": ["Namaste", "Ji"],
                    "avoid": ["slang"]
                },
                "pricing_psychology": {
                    "preferred_endings": ["99", "00"],
                    "avoid": ["97"]
                },
                "color_preferences": {
                    "auspicious": ["red", "gold"],
                    "avoid": ["black"]
                },
                "timing_preferences": {
                    "morning": "preferred"
                }
            }
        }
    }
    
    with patch("backend.services.evaluation.load_cities", return_value=mock_cities):
        result = _build_cultural_context("jaipur")
        
        assert result["tone"] == "formal"
        assert result["formality"] == "high"
        assert result["key_phrases"] == ["Namaste", "Ji"]
        assert result["avoid"] == ["slang"]
        assert result["pricing_preferred_endings"] == ["99", "00"]
        assert result["pricing_avoid"] == ["97"]
        assert result["color_auspicious"] == ["red", "gold"]
        assert result["color_avoid"] == ["black"]
        assert result["timing_preferences"] == {"morning": "preferred"}


def test_build_cultural_context_non_dict_cities():
    """Test _build_cultural_context when cities is not a dict (Line 26)."""
    with patch("backend.services.evaluation.load_cities", return_value=[]):
        result = _build_cultural_context("jaipur")
        
        assert result["tone"] == ""
        assert result["formality"] == ""


def test_build_cultural_context_no_cultural():
    """Test _build_cultural_context when no cultural_context (Lines 27-29)."""
    mock_cities = {"jaipur": {}}
    
    with patch("backend.services.evaluation.load_cities", return_value=mock_cities):
        result = _build_cultural_context("jaipur")
        
        assert result["tone"] == ""


def test_build_cultural_context_non_dict_cultural():
    """Test _build_cultural_context when cultural_context is not a dict (Line 28-29)."""
    mock_cities = {"jaipur": {"cultural_context": "invalid"}}
    
    with patch("backend.services.evaluation.load_cities", return_value=mock_cities):
        result = _build_cultural_context("jaipur")
        
        assert result["tone"] == ""


def test_build_cultural_context_non_dict_comms():
    """Test _build_cultural_context when communication_style is not a dict (Line 32-35)."""
    mock_cities = {
        "jaipur": {
            "cultural_context": {
                "communication_style": "invalid"
            }
        }
    }
    
    with patch("backend.services.evaluation.load_cities", return_value=mock_cities):
        result = _build_cultural_context("jaipur")
        
        assert result["tone"] == ""


# =============================================================================
# Test Cultural Safety Score
# =============================================================================

def test_cultural_safety_score():
    """Test cultural_safety_score function (Lines 60-73)."""
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.95, "issues": []}
        
        result = cultural_safety_score(
            text="Test campaign text",
            city="Jaipur",
            cta="Buy Now",
            offer="50% off"
        )
        
        assert result["score"] == 0.95
        mock_eval.assert_called_once()


def test_cultural_safety_score_none_text():
    """Test cultural_safety_score with None text (Line 69)."""
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 1.0}
        
        cultural_safety_score(text=None, city="Jaipur")
        
        # Should handle None gracefully
        call_args = mock_eval.call_args
        assert call_args[1]["text"] == ""


# =============================================================================
# Test Expert Campaigns Loading
# =============================================================================

def test_load_expert_campaigns_file_not_exist():
    """Test load_expert_campaigns when file doesn't exist (Line 77-78)."""
    with patch.object(Path, "exists", return_value=False):
        result = load_expert_campaigns()
        
        assert result == []


def test_load_expert_campaigns_success():
    """Test load_expert_campaigns successful loading (Lines 79-90)."""
    mock_data = [
        {"id": "1", "text": "Campaign 1", "city": "Jaipur"},
        {"id": "2", "text": "Campaign 2", "city": "Mumbai"}
    ]
    mock_content = "\n".join([json.dumps(d) for d in mock_data])
    
    with patch.object(Path, "exists", return_value=True):
        with patch.object(Path, "read_text", return_value=mock_content):
            result = load_expert_campaigns()
            
            assert len(result) == 2
            assert result[0]["id"] == "1"


def test_load_expert_campaigns_empty_lines():
    """Test load_expert_campaigns skips empty lines (Line 82-83)."""
    mock_content = '\n{"id": "1"}\n\n{"id": "2"}\n'
    
    with patch.object(Path, "exists", return_value=True):
        with patch.object(Path, "read_text", return_value=mock_content):
            result = load_expert_campaigns()
            
            assert len(result) == 2


def test_load_expert_campaigns_json_error():
    """Test load_expert_campaigns handles JSON errors (Line 86-87)."""
    mock_content = '{"valid": true}\ninvalid json{"valid": false}'
    
    with patch.object(Path, "exists", return_value=True):
        with patch.object(Path, "read_text", return_value=mock_content):
            result = load_expert_campaigns()
            
            # Should skip invalid lines
            assert len(result) == 1
            assert result[0]["valid"] is True


def test_load_expert_campaigns_non_dict_records():
    """Test load_expert_campaigns filters non-dict records (Line 88-89)."""
    mock_content = '"string record"\n{"id": "1"}\n[1, 2, 3]'
    
    with patch.object(Path, "exists", return_value=True):
        with patch.object(Path, "read_text", return_value=mock_content):
            result = load_expert_campaigns()
            
            # Should only include dict records
            assert len(result) == 1
            assert result[0]["id"] == "1"


# =============================================================================
# Test Matches Filters
# =============================================================================

def test_matches_filters_all_match():
    """Test _matches_filters when all filters match (Lines 93-105)."""
    example = {
        "city": "Jaipur",
        "festival": "Diwali",
        "business_type": "Retail",
        "language": "Hindi"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is True


def test_matches_filters_city_mismatch():
    """Test _matches_filters when city doesn't match."""
    example = {
        "city": "Mumbai",
        "festival": "Diwali",
        "business_type": "Retail",
        "language": "Hindi"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is False


def test_matches_filters_festival_mismatch():
    """Test _matches_filters when festival doesn't match."""
    example = {
        "city": "Jaipur",
        "festival": "Holi",
        "business_type": "Retail",
        "language": "Hindi"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is False


# =============================================================================
# Test Compare Campaign to Experts
# =============================================================================

def test_compare_campaign_no_examples():
    """Test compare_campaign_to_experts with no examples (Lines 130-142)."""
    with patch("backend.services.evaluation.load_expert_campaigns", return_value=[]):
        with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
            mock_eval.return_value = {"score": 0.8}
            
            result = compare_campaign_to_experts(
                text="Test campaign",
                city="Jaipur",
                festival="Diwali",
                business_type="Retail",
                language="Hindi"
            )
            
            assert result["similarity_score"] == 0.0
            assert result["best_match"] == {}
            assert result["matched_examples"] == 0
            assert "No expert campaigns available" in result["warnings"][0]


def test_compare_campaign_no_filtered_matches():
    """Test compare_campaign_to_experts when no filters match (Lines 149-151)."""
    examples = [
        {"id": "1", "city": "Mumbai", "festival": "Holi", "business_type": "Other", "language": "Marathi", "text": "Test"}
    ]
    
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Test campaign",
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=examples
        )
        
        assert "No expert campaigns matched filters" in result["warnings"][0]


def test_compare_campaign_exclude_id():
    """Test compare_campaign_to_experts with exclude_id (Lines 156-157)."""
    examples = [
        {"id": "1", "city": "Jaipur", "festival": "Diwali", "business_type": "Retail", "language": "Hindi", "text": "Best campaign"},
        {"id": "2", "city": "Jaipur", "festival": "Diwali", "business_type": "Retail", "language": "Hindi", "text": "Another campaign"}
    ]
    
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Another campaign",
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=examples,
            exclude_id="2"
        )
        
        # Should match example 1, not example 2 (excluded)
        assert result["best_match"]["id"] == "1"


def test_compare_campaign_empty_candidate_text():
    """Test compare_campaign_to_experts with empty candidate text (Lines 159-160)."""
    examples = [
        {"id": "1", "city": "Jaipur", "festival": "Diwali", "business_type": "Retail", "language": "Hindi", "text": ""}
    ]
    
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Test campaign",
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=examples
        )
        
        # Should skip empty text examples
        assert "No valid expert text found" in result["warnings"][0]


def test_compare_campaign_low_similarity():
    """Test compare_campaign_to_experts with low similarity warning (Lines 172-173)."""
    examples = [
        {"id": "1", "city": "Jaipur", "festival": "Diwali", "business_type": "Retail", "language": "Hindi", 
         "text": "Completely different text that doesn't match at all"}
    ]
    
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Short",
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=examples
        )
        
        # Should have low similarity warning
        assert any("Low similarity" in w for w in result["warnings"])


def test_compare_campaign_success():
    """Test compare_campaign_to_experts successful comparison."""
    examples = [
        {"id": "1", "city": "Jaipur", "festival": "Diwali", "business_type": "Retail", "language": "Hindi", 
         "text": "Diwali sale in Jaipur retail store", "source": "expert"}
    ]
    
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.95, "issues": []}
        
        result = compare_campaign_to_experts(
            text="Diwali sale in Jaipur retail store",
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=examples
        )
        
        assert result["similarity_score"] > 0.9
        assert result["best_match"]["id"] == "1"
        assert result["matched_examples"] == 1
        assert "cultural_safety" in result


def test_compare_campaign_none_text():
    """Test compare_campaign_to_experts with None text (Line 120)."""
    with patch("backend.services.evaluation.evaluate_cultural_safety") as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text=None,
            city="Jaipur",
            festival="Diwali",
            business_type="Retail",
            language="Hindi",
            expert_examples=[]
        )
        
        # Should handle None gracefully
        assert result["similarity_score"] == 0.0
