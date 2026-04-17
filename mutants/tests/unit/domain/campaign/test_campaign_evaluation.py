"""Tests for evaluation.py (backend/domain/campaign/evaluation.py).

Campaign evaluation and comparison to expert benchmarks tests.
"""
import pytest
import json
from unittest.mock import MagicMock, patch

from backend.domain.campaign.evaluation import (
    _normalize_key,
    _normalize_festival,
    _build_cultural_context,
    cultural_safety_score,
    load_expert_campaigns,
    _matches_filters,
    compare_campaign_to_experts,
)


@pytest.mark.unit
def test_normalize_key():
    """Test key normalization."""
    assert _normalize_key("  Mumbai  ") == "mumbai"
    assert _normalize_key("DIWALI") == "diwali"
    assert _normalize_key(None) == ""


@pytest.mark.unit
def test_normalize_festival():
    """Test festival normalization."""
    assert _normalize_festival("diwali_2026") == "diwali"
    assert _normalize_festival("holi") == "holi"
    assert _normalize_festival(None) == ""


@pytest.mark.unit
def test_build_cultural_context():
    """Test cultural context building."""
    with patch('backend.domain.campaign.evaluation.load_cities') as mock_load:
        mock_load.return_value = {
            "mumbai": {
                "cultural_context": {
                    "communication_style": {
                        "tone": "friendly",
                        "formality": "casual",
                        "key_phrases": ["hello", "namaste"],
                        "avoid": ["aggressive"]
                    },
                    "pricing_psychology": {
                        "preferred_endings": ["99", "49"],
                        "avoid": ["00"]
                    },
                    "color_preferences": {
                        "auspicious": ["red", "gold"],
                        "avoid": ["black"]
                    },
                    "timing_preferences": {"morning": "good"}
                }
            }
        }
        
        context = _build_cultural_context("mumbai")
        
        assert context["tone"] == "friendly"
        assert context["formality"] == "casual"
        assert "red" in context["color_auspicious"]


@pytest.mark.unit
def test_build_cultural_context_missing_data():
    """Test cultural context with missing city data."""
    with patch('backend.domain.campaign.evaluation.load_cities') as mock_load:
        mock_load.return_value = {}
        
        context = _build_cultural_context("unknown_city")
        
        assert context["tone"] == ""
        assert context["formality"] == ""


@pytest.mark.unit
def test_build_cultural_context_non_dict():
    """Test cultural context when data is not a dict."""
    with patch('backend.domain.campaign.evaluation.load_cities') as mock_load:
        mock_load.return_value = ["not", "a", "dict"]  # List instead of dict
        
        context = _build_cultural_context("mumbai")
        
        assert context["tone"] == ""


@pytest.mark.unit
def test_cultural_safety_score():
    """Test cultural safety score calculation."""
    with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
        mock_eval.return_value = {"score": 0.85, "safe": True}
        
        result = cultural_safety_score(
            text="Celebrate Diwali with special offers!",
            city="mumbai",
            cta="Shop Now",
            offer="20% off"
        )
        
        assert result["score"] == 0.85
        assert result["safe"] is True


@pytest.mark.unit
def test_load_expert_campaigns_not_found():
    """Test loading expert campaigns when file not found."""
    with patch('backend.domain.campaign.evaluation.DATA_PATH') as mock_path:
        mock_path.exists.return_value = False
        
        result = load_expert_campaigns()
        
        assert result == []


@pytest.mark.unit
def test_load_expert_campaigns_success():
    """Test loading expert campaigns successfully."""
    with patch('backend.domain.campaign.evaluation.DATA_PATH') as mock_path:
        mock_path.exists.return_value = True
        mock_path.read_text.return_value = json.dumps({
            "id": "1",
            "text": "Expert campaign text",
            "city": "mumbai",
            "festival": "diwali"
        })
        
        result = load_expert_campaigns()
        
        assert len(result) == 1
        assert result[0]["id"] == "1"


@pytest.mark.unit
def test_load_expert_campaigns_invalid_json():
    """Test loading expert campaigns with invalid JSON."""
    with patch('backend.domain.campaign.evaluation.DATA_PATH') as mock_path:
        mock_path.exists.return_value = True
        mock_path.read_text.return_value = "invalid json\n{\"valid\": \"json\"}"
        
        result = load_expert_campaigns()
        
        assert len(result) == 1  # Only valid JSON loaded


@pytest.mark.unit
def test_matches_filters_exact_match():
    """Test filter matching with exact values."""
    example = {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "jewelry",
        "language": "hindi"
    }
    
    result = _matches_filters(example, "mumbai", "diwali", "jewelry", "hindi")
    
    assert result is True


@pytest.mark.unit
def test_matches_filters_no_match():
    """Test filter matching with non-matching values."""
    example = {
        "city": "delhi",
        "festival": "holi",
        "business_type": "clothing",
        "language": "english"
    }
    
    result = _matches_filters(example, "mumbai", "diwali", "jewelry", "hindi")
    
    assert result is False


@pytest.mark.unit
def test_matches_filters_festival_normalization():
    """Test filter matching with festival normalization."""
    example = {
        "city": "mumbai",
        "festival": "diwali_2026",  # Has suffix
        "business_type": "jewelry",
        "language": "hindi"
    }
    
    result = _matches_filters(example, "mumbai", "diwali", "jewelry", "hindi")
    
    assert result is True


@pytest.mark.unit
def test_compare_campaign_no_experts():
    """Test campaign comparison when no expert campaigns available."""
    with patch('backend.domain.campaign.evaluation.load_expert_campaigns') as mock_load:
        mock_load.return_value = []
        
        with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
            mock_eval.return_value = {"score": 0.8}
            
            result = compare_campaign_to_experts(
                text="Test campaign",
                city="mumbai",
                festival="diwali",
                business_type="jewelry",
                language="hindi"
            )
            
            assert result["similarity_score"] == 0.0
            assert "No expert campaigns available" in result["warnings"][0]


@pytest.mark.unit
def test_compare_campaign_with_match():
    """Test campaign comparison with matching expert campaigns."""
    expert_examples = [
        {
            "id": "1",
            "text": "Celebrate Diwali with amazing jewelry offers in Mumbai!",
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi"
        },
        {
            "id": "2",
            "text": "Completely different text that doesn't match",
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi"
        }
    ]
    
    with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
        mock_eval.return_value = {"score": 0.9}
        
        result = compare_campaign_to_experts(
            text="Celebrate Diwali with amazing jewelry offers in Mumbai!",
            city="mumbai",
            festival="diwali",
            business_type="jewelry",
            language="hindi",
            expert_examples=expert_examples
        )
        
        assert result["similarity_score"] > 0.8  # Should be high similarity
        assert result["matched_examples"] == 2
        assert "best_match" in result


@pytest.mark.unit
def test_compare_campaign_low_similarity():
    """Test campaign comparison with low similarity warning."""
    expert_examples = [
        {
            "id": "1",
            "text": "Expert campaign about Diwali jewelry",
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi"
        }
    ]
    
    with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
        mock_eval.return_value = {"score": 0.7}
        
        result = compare_campaign_to_experts(
            text="Totally unrelated text about cars and technology",  # Low similarity
            city="mumbai",
            festival="diwali",
            business_type="jewelry",
            language="hindi",
            expert_examples=expert_examples
        )
        
        assert result["similarity_score"] < 0.6
        assert any("Low similarity" in w for w in result["warnings"])


@pytest.mark.unit
def test_compare_campaign_exclude_id():
    """Test campaign comparison with excluded ID."""
    expert_examples = [
        {
            "id": "exclude_this",
            "text": "Best matching text",
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi"
        },
        {
            "id": "include_this",
            "text": "Second best matching text",
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi"
        }
    ]
    
    with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Second best matching text",
            city="mumbai",
            festival="diwali",
            business_type="jewelry",
            language="hindi",
            expert_examples=expert_examples,
            exclude_id="exclude_this"
        )
        
        # Should match the second example since first is excluded
        assert result["best_match"]["id"] == "include_this"


@pytest.mark.unit
def test_compare_campaign_no_matching_filters():
    """Test campaign comparison when no campaigns match filters."""
    expert_examples = [
        {
            "id": "1",
            "text": "Campaign for Delhi",
            "city": "delhi",
            "festival": "holi",
            "business_type": "clothing",
            "language": "hindi"
        }
    ]
    
    with patch('backend.domain.campaign.evaluation.evaluate_cultural_safety') as mock_eval:
        mock_eval.return_value = {"score": 0.8}
        
        result = compare_campaign_to_experts(
            text="Campaign for Mumbai",
            city="mumbai",
            festival="diwali",
            business_type="jewelry",
            language="hindi",
            expert_examples=expert_examples
        )
        
        # Should use full dataset when no filters match
        assert any("No expert campaigns matched filters" in w for w in result["warnings"])
        assert result["matched_examples"] == 1
