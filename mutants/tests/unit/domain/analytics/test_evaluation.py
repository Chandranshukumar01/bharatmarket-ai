"""Tests for backend.domain.analytics.evaluation module.

This module tests campaign evaluation functions including cultural safety scoring
and comparison against expert campaigns.
"""
import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open
from difflib import SequenceMatcher


# ============================================================================
# Tests for _normalize_key function
# ============================================================================

@pytest.mark.unit
def test_normalize_key_basic():
    """Test basic key normalization."""
    from backend.domain.analytics.evaluation import _normalize_key
    
    result = _normalize_key("  Diwali  ")
    assert result == "diwali"


@pytest.mark.unit
def test_normalize_key_empty():
    """Test normalizing empty string."""
    from backend.domain.analytics.evaluation import _normalize_key
    
    result = _normalize_key("")
    assert result == ""


@pytest.mark.unit
def test_normalize_key_none():
    """Test normalizing None."""
    from backend.domain.analytics.evaluation import _normalize_key
    
    result = _normalize_key(None)
    assert result == ""


@pytest.mark.unit
def test_normalize_key_case():
    """Test key normalization lowercases."""
    from backend.domain.analytics.evaluation import _normalize_key
    
    result = _normalize_key("NEW_DELHI")
    assert result == "new_delhi"


# ============================================================================
# Tests for _normalize_festival function
# ============================================================================

@pytest.mark.unit
def test_normalize_festival_basic():
    """Test basic festival normalization."""
    from backend.domain.analytics.evaluation import _normalize_festival
    
    result = _normalize_festival("diwali_celebration")
    assert result == "diwali"


@pytest.mark.unit
def test_normalize_festival_no_underscore():
    """Test festival without underscore."""
    from backend.domain.analytics.evaluation import _normalize_festival
    
    result = _normalize_festival("holi")
    assert result == "holi"


@pytest.mark.unit
def test_normalize_festival_empty():
    """Test normalizing empty festival."""
    from backend.domain.analytics.evaluation import _normalize_festival
    
    result = _normalize_festival("")
    assert result == ""


# ============================================================================
# Tests for _build_cultural_context function
# ============================================================================

@pytest.mark.unit
@patch("backend.domain.analytics.evaluation.load_cities")
def test_build_cultural_context_success(mock_load_cities):
    """Test building cultural context with valid city data."""
    from backend.domain.analytics.evaluation import _build_cultural_context
    
    mock_load_cities.return_value = {
        "jaipur": {
            "cultural_context": {
                "communication_style": {
                    "tone": "formal",
                    "formality": "high",
                    "key_phrases": ["namaste", "ji"],
                    "avoid": ["slang"]
                },
                "pricing_psychology": {
                    "preferred_endings": ["99", "49"],
                    "avoid": ["round"]
                },
                "color_preferences": {
                    "auspicious": ["red", "gold"],
                    "avoid": ["black"]
                },
                "timing_preferences": {"morning": "preferred"}
            }
        }
    }
    
    result = _build_cultural_context("jaipur")
    
    assert result["tone"] == "formal"
    assert result["formality"] == "high"
    assert result["key_phrases"] == ["namaste", "ji"]
    assert result["avoid"] == ["slang"]
    assert result["pricing_preferred_endings"] == ["99", "49"]
    assert result["color_auspicious"] == ["red", "gold"]


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation.load_cities")
def test_build_cultural_context_city_not_found(mock_load_cities):
    """Test building cultural context when city not found."""
    from backend.domain.analytics.evaluation import _build_cultural_context
    
    mock_load_cities.return_value = {"mumbai": {}}
    
    result = _build_cultural_context("jaipur")
    
    # Should return empty defaults
    assert result["tone"] == ""
    assert result["key_phrases"] == []


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation.load_cities")
def test_build_cultural_context_no_cultural_data(mock_load_cities):
    """Test building context when city exists but has no cultural data."""
    from backend.domain.analytics.evaluation import _build_cultural_context
    
    mock_load_cities.return_value = {"jaipur": {}}
    
    result = _build_cultural_context("jaipur")
    
    assert result["tone"] == ""
    assert result["key_phrases"] == []


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation.load_cities")
def test_build_cultural_context_invalid_communication(mock_load_cities):
    """Test building context with invalid communication_style type."""
    from backend.domain.analytics.evaluation import _build_cultural_context
    
    mock_load_cities.return_value = {
        "jaipur": {
            "cultural_context": {
                "communication_style": "invalid_string"  # Should be dict
            }
        }
    }
    
    result = _build_cultural_context("jaipur")
    
    # Should handle gracefully
    assert result["tone"] == ""


# ============================================================================
# Tests for cultural_safety_score function
# ============================================================================

@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_cultural_safety_score_basic(mock_evaluate, mock_build_context):
    """Test cultural safety score calculation."""
    from backend.domain.analytics.evaluation import cultural_safety_score
    
    mock_build_context.return_value = {"tone": "formal"}
    mock_evaluate.return_value = {"score": 0.95, "safe": True}
    
    result = cultural_safety_score(
        text="Celebrate Diwali with us!",
        city="jaipur"
    )
    
    assert result["score"] == 0.95
    assert result["safe"] is True
    mock_evaluate.assert_called_once()


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_cultural_safety_score_with_cta_offer(mock_evaluate, mock_build_context):
    """Test cultural safety score with CTA and offer."""
    from backend.domain.analytics.evaluation import cultural_safety_score
    
    mock_build_context.return_value = {"tone": "formal"}
    mock_evaluate.return_value = {"score": 0.90}
    
    result = cultural_safety_score(
        text="Shop now for Diwali!",
        city="jaipur",
        cta="Shop Now",
        offer="50% off"
    )
    
    # Verify CTA and offer were passed to evaluation
    call_args = mock_evaluate.call_args
    assert call_args[1]["cta"] == "Shop Now"
    assert call_args[1]["offer"] == "50% off"


# ============================================================================
# Tests for load_expert_campaigns function
# ============================================================================

@pytest.mark.unit
@patch("pathlib.Path.exists")
@patch("pathlib.Path.read_text")
def test_load_expert_campaigns_success(mock_read_text, mock_exists):
    """Test loading expert campaigns from file."""
    from backend.domain.analytics.evaluation import load_expert_campaigns
    
    mock_exists.return_value = True
    mock_read_text.return_value = json.dumps({
        "id": "camp1",
        "text": "Expert campaign text",
        "city": "jaipur",
        "festival": "diwali"
    }) + "\n" + json.dumps({
        "id": "camp2",
        "text": "Another expert campaign",
        "city": "mumbai",
        "festival": "holi"
    })
    
    result = load_expert_campaigns()
    
    assert len(result) == 2
    assert result[0]["id"] == "camp1"
    assert result[1]["id"] == "camp2"


@pytest.mark.unit
@patch("pathlib.Path.exists")
def test_load_expert_campaigns_file_not_found(mock_exists):
    """Test loading when file doesn't exist."""
    from backend.domain.analytics.evaluation import load_expert_campaigns
    
    mock_exists.return_value = False
    
    result = load_expert_campaigns()
    
    assert result == []


@pytest.mark.unit
@patch("pathlib.Path.exists")
@patch("pathlib.Path.read_text")
def test_load_expert_campaigns_invalid_json(mock_read_text, mock_exists):
    """Test loading with invalid JSON lines."""
    from backend.domain.analytics.evaluation import load_expert_campaigns
    
    mock_exists.return_value = True
    mock_read_text.return_value = '{"valid": "json"}\ninvalid json\n{"another": "valid"}'
    
    result = load_expert_campaigns()
    
    # Should skip invalid line
    assert len(result) == 2


@pytest.mark.unit
@patch("pathlib.Path.exists")
@patch("pathlib.Path.read_text")
def test_load_expert_campaigns_empty_lines(mock_read_text, mock_exists):
    """Test loading with empty lines in file."""
    from backend.domain.analytics.evaluation import load_expert_campaigns
    
    mock_exists.return_value = True
    mock_read_text.return_value = '{"id": "1"}\n\n\n{"id": "2"}'
    
    result = load_expert_campaigns()
    
    # Should skip empty lines
    assert len(result) == 2


# ============================================================================
# Tests for _matches_filters function
# ============================================================================

@pytest.mark.unit
def test_matches_filters_exact_match():
    """Test filter matching with exact values."""
    from backend.domain.analytics.evaluation import _matches_filters
    
    example = {
        "city": "jaipur",
        "festival": "diwali_festival",
        "business_type": "retail",
        "language": "hindi"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is True


@pytest.mark.unit
def test_matches_filters_case_insensitive():
    """Test filter matching is case insensitive."""
    from backend.domain.analytics.evaluation import _matches_filters
    
    example = {
        "city": "JAIPUR",
        "festival": "DIWALI",
        "business_type": "RETAIL",
        "language": "HINDI"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is True


@pytest.mark.unit
def test_matches_filters_no_match():
    """Test filter matching when values don't match."""
    from backend.domain.analytics.evaluation import _matches_filters
    
    example = {
        "city": "mumbai",
        "festival": "holi",
        "business_type": "retail",
        "language": "hindi"
    }
    
    result = _matches_filters(example, "jaipur", "diwali", "retail", "hindi")
    
    assert result is False


# ============================================================================
# Tests for compare_campaign_to_experts function
# ============================================================================

@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_compare_campaign_no_experts(mock_evaluate, mock_build_context):
    """Test comparison when no expert examples available."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    result = compare_campaign_to_experts(
        text="Test campaign",
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi",
        expert_examples=[]
    )
    
    assert result["similarity_score"] == 0.0
    assert result["matched_examples"] == 0
    assert "No expert campaigns available" in result["warnings"][0]


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_compare_campaign_no_matching_filters(mock_evaluate, mock_build_context):
    """Test comparison when no examples match filters."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    experts = [{
        "id": "1",
        "text": "Expert text",
        "city": "mumbai",  # Different city
        "festival": "holi",
        "business_type": "retail",
        "language": "hindi"
    }]
    
    result = compare_campaign_to_experts(
        text="Test campaign",
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi",
        expert_examples=experts
    )
    
    # Should fallback to using all examples
    assert "No expert campaigns matched filters" in result["warnings"][0]
    assert result["matched_examples"] == 1  # Uses full dataset


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_compare_campaign_finds_best_match(mock_evaluate, mock_build_context):
    """Test finding best matching expert campaign."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    experts = [
        {
            "id": "1",
            "text": "Completely different text about festivals",
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "language": "hindi"
        },
        {
            "id": "2",
            "text": "Celebrate Diwali in Jaipur with amazing offers",  # More similar
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "language": "hindi"
        }
    ]
    
    result = compare_campaign_to_experts(
        text="Celebrate Diwali in Jaipur",
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi",
        expert_examples=experts
    )
    
    # Should find the more similar one as best match
    assert result["best_match"]["id"] == "2"
    assert result["similarity_score"] > 0.5  # Should be reasonably high


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_compare_campaign_excludes_id(mock_evaluate, mock_build_context):
    """Test that exclude_id filters out matching example."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    experts = [
        {
            "id": "exclude-me",
            "text": "This is the best match normally",
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "language": "hindi"
        },
        {
            "id": "use-me",
            "text": "This should be used instead",
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "language": "hindi"
        }
    ]
    
    result = compare_campaign_to_experts(
        text="This is the best match normally",  # Would match first one
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi",
        expert_examples=experts,
        exclude_id="exclude-me"
    )
    
    # Should use second one since first is excluded
    assert result["best_match"]["id"] == "use-me"


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
def test_compare_campaign_low_similarity_warning(mock_evaluate, mock_build_context):
    """Test warning when similarity is below 0.6."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    experts = [{
        "id": "1",
        "text": "Completely unrelated text that has nothing in common",
        "city": "jaipur",
        "festival": "diwali",
        "business_type": "retail",
        "language": "hindi"
    }]
    
    result = compare_campaign_to_experts(
        text="Buy our products now great deals",
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi",
        expert_examples=experts
    )
    
    # Should warn about low similarity
    assert any("Low similarity" in w for w in result["warnings"])


@pytest.mark.unit
@patch("backend.domain.analytics.evaluation._build_cultural_context")
@patch("backend.domain.analytics.evaluation.evaluate_cultural_safety")
@patch("backend.domain.analytics.evaluation.load_expert_campaigns")
def test_compare_campaign_uses_loaded_experts(mock_load_experts, mock_evaluate, mock_build_context):
    """Test that function loads experts when none provided."""
    from backend.domain.analytics.evaluation import compare_campaign_to_experts
    
    mock_load_experts.return_value = [{
        "id": "1",
        "text": "Expert loaded from file",
        "city": "jaipur",
        "festival": "diwali",
        "business_type": "retail",
        "language": "hindi"
    }]
    mock_build_context.return_value = {}
    mock_evaluate.return_value = {"safe": True}
    
    result = compare_campaign_to_experts(
        text="Test campaign",
        city="jaipur",
        festival="diwali",
        business_type="retail",
        language="hindi"
        # No expert_examples provided
    )
    
    mock_load_experts.assert_called_once()
    assert result["matched_examples"] == 1
