"""Tests for validation.py (backend/domain/common/validation.py).

Cultural validation and safety checks tests.
"""
import pytest
from backend.domain.common.validation import (
    _normalize_text,
    _coerce_list,
    _extract_numbers,
    evaluate_cultural_safety,
)


@pytest.mark.unit
def test_normalize_text():
    """Test text normalization."""
    assert _normalize_text("Hello World") == "hello world"
    assert _normalize_text("  MIXED Case  ") == "mixed case"
    assert _normalize_text(None) == ""
    assert _normalize_text("") == ""


@pytest.mark.unit
def test_coerce_list_with_list():
    """Test coercing a list."""
    result = _coerce_list(["a", "b", "c"])
    assert result == ["a", "b", "c"]


@pytest.mark.unit
def test_coerce_list_with_none():
    """Test coercing None."""
    result = _coerce_list(None)
    assert result == []


@pytest.mark.unit
def test_coerce_list_with_single_value():
    """Test coercing a single value."""
    result = _coerce_list("single")
    assert result == ["single"]


@pytest.mark.unit
def test_coerce_list_with_mixed_values():
    """Test coercing list with None values."""
    result = _coerce_list(["a", None, "b"])
    assert result == ["a", "b"]


@pytest.mark.unit
def test_extract_numbers():
    """Test extracting numbers from text."""
    result = _extract_numbers("Price is $499 and discount is 50%")
    assert "499" in result
    assert "50" in result


@pytest.mark.unit
def test_extract_numbers_empty():
    """Test extracting numbers from empty text."""
    result = _extract_numbers("")
    assert result == []


@pytest.mark.unit
def test_extract_numbers_none():
    """Test extracting numbers from None."""
    result = _extract_numbers(None)
    assert result == []


@pytest.mark.unit
def test_evaluate_cultural_safety_pass():
    """Test cultural safety evaluation - all checks pass."""
    cultural_context = {
        "avoid": ["offensive"],
        "color_avoid": ["black"],
        "key_phrases": ["namaste"],
        "pricing_preferred_endings": ["99"],
        "pricing_avoid": ["00"]
    }
    
    result = evaluate_cultural_safety(
        text="Welcome! Namaste! Special offer at ₹499",
        cultural_context=cultural_context,
        cta="Shop Now",
        offer="20% off"
    )
    
    assert result["score"] > 0.8
    assert result["passed"] is True
    assert result["checks"]["avoid_phrases"] is True
    assert result["checks"]["avoid_colors"] is True


@pytest.mark.unit
def test_evaluate_cultural_safety_with_avoid_phrases():
    """Test cultural safety with avoid phrases detected."""
    cultural_context = {
        "avoid": ["offensive", "bad word"],
        "color_avoid": [],
        "key_phrases": [],
        "pricing_preferred_endings": [],
        "pricing_avoid": []
    }
    
    result = evaluate_cultural_safety(
        text="This contains a bad word phrase",
        cultural_context=cultural_context
    )
    
    assert result["checks"]["avoid_phrases"] is False
    assert len(result["warnings"]) > 0
    assert result["score"] < 1.0


@pytest.mark.unit
def test_evaluate_cultural_safety_with_avoid_colors():
    """Test cultural safety with avoid colors detected."""
    cultural_context = {
        "avoid": [],
        "color_avoid": ["black", "dark"],
        "key_phrases": [],
        "pricing_preferred_endings": [],
        "pricing_avoid": []
    }
    
    result = evaluate_cultural_safety(
        text="Beautiful black color theme",
        cultural_context=cultural_context
    )
    
    assert result["checks"]["avoid_colors"] is False
    assert any("color" in w.lower() for w in result["warnings"])


@pytest.mark.unit
def test_evaluate_cultural_safety_with_key_phrases():
    """Test cultural safety with key phrases present."""
    cultural_context = {
        "avoid": [],
        "color_avoid": [],
        "key_phrases": ["namaste", "welcome"],
        "pricing_preferred_endings": [],
        "pricing_avoid": []
    }
    
    result = evaluate_cultural_safety(
        text="Namaste and welcome to our store!",
        cultural_context=cultural_context
    )
    
    assert result["checks"]["key_phrases"] is True
    assert any("local phrases" in i.lower() for i in result["insights"])


@pytest.mark.unit
def test_evaluate_cultural_safety_missing_key_phrases():
    """Test cultural safety without key phrases."""
    cultural_context = {
        "avoid": [],
        "color_avoid": [],
        "key_phrases": ["namaste", "pranam"],
        "pricing_preferred_endings": [],
        "pricing_avoid": []
    }
    
    result = evaluate_cultural_safety(
        text="Hello everyone!",  # Missing key phrases
        cultural_context=cultural_context
    )
    
    assert result["checks"]["key_phrases"] is False
    assert any("phrases" in w.lower() for w in result["warnings"])


@pytest.mark.unit
def test_evaluate_cultural_safety_pricing_preferred():
    """Test cultural safety with preferred pricing endings."""
    cultural_context = {
        "avoid": [],
        "color_avoid": [],
        "key_phrases": [],
        "pricing_preferred_endings": ["99", "49"],
        "pricing_avoid": ["00"]
    }
    
    result = evaluate_cultural_safety(
        text="Special price ₹999 only!",
        cultural_context=cultural_context
    )
    
    assert result["checks"]["pricing_preferred"] is True
    assert result["checks"]["pricing_avoid"] is True


@pytest.mark.unit
def test_evaluate_cultural_safety_pricing_avoid():
    """Test cultural safety with avoided pricing endings."""
    cultural_context = {
        "avoid": [],
        "color_avoid": [],
        "key_phrases": [],
        "pricing_preferred_endings": ["99"],
        "pricing_avoid": ["00"]
    }
    
    result = evaluate_cultural_safety(
        text="Flat ₹500.00 price",  # Ends with 00
        cultural_context=cultural_context
    )
    
    assert result["checks"]["pricing_avoid"] is False
    assert any("pricing" in w.lower() for w in result["warnings"])


@pytest.mark.unit
def test_evaluate_cultural_safety_missing_cta():
    """Test cultural safety with missing CTA."""
    cultural_context = {}
    
    result = evaluate_cultural_safety(
        text="Great offers available!",
        cultural_context=cultural_context,
        cta="",  # Empty CTA
        offer="20% off"
    )
    
    assert result["checks"]["cta_present"] is False
    assert any("call-to-action" in w.lower() for w in result["warnings"])


@pytest.mark.unit
def test_evaluate_cultural_safety_missing_offer():
    """Test cultural safety with missing offer."""
    cultural_context = {}
    
    result = evaluate_cultural_safety(
        text="Check out our store!",
        cultural_context=cultural_context,
        cta="Visit Now",
        offer=""  # Empty offer
    )
    
    assert result["checks"]["offer_present"] is False
    assert any("offer" in w.lower() for w in result["warnings"])


@pytest.mark.unit
def test_evaluate_cultural_safety_score_bounds():
    """Test that score is bounded between 0 and 1."""
    # Create context that will cause many deductions
    cultural_context = {
        "avoid": ["bad", "terrible", "awful"],
        "color_avoid": ["black", "white", "red"],
        "key_phrases": ["namaste"],
        "pricing_preferred_endings": ["99"],
        "pricing_avoid": ["00", "50"]
    }
    
    text = "bad terrible awful black white red pricing 100 250"
    
    result = evaluate_cultural_safety(
        text=text,
        cultural_context=cultural_context,
        cta="",
        offer=""
    )
    
    # Score should be clamped to minimum 0
    assert 0.0 <= result["score"] <= 1.0
    assert result["passed"] is False  # Should fail with low score


@pytest.mark.unit
def test_evaluate_cultural_safety_no_context():
    """Test cultural safety with empty context."""
    result = evaluate_cultural_safety(
        text="Generic marketing text",
        cultural_context={},
        cta="Click Here",
        offer="Great Deals"
    )
    
    # Should pass with default checks
    assert result["score"] > 0
    assert "checks" in result
    assert "warnings" in result
    assert "insights" in result
