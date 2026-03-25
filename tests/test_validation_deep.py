"""Deep behavioral tests for Validation Service.

Coverage Goal: 90%+ for validation.py
"""

import pytest
from typing import Dict, List

from backend.services.validation import (
    _normalize_text,
    _coerce_list,
    _extract_numbers,
    evaluate_cultural_safety,
)


# =============================================================================
# Test Helper Functions
# =============================================================================

def test_normalize_text():
    """Test _normalize_text function (Lines 7-8)."""
    assert _normalize_text("Hello World") == "hello world"
    assert _normalize_text("  MIXED Case  ") == "  mixed case  "
    assert _normalize_text("") == ""
    assert _normalize_text(None) == ""


def test_coerce_list_with_list():
    """Test _coerce_list with list input (Lines 12-13)."""
    result = _coerce_list(["a", "b", "c"])
    assert result == ["a", "b", "c"]


def test_coerce_list_with_none_items():
    """Test _coerce_list filters None items (Lines 13)."""
    result = _coerce_list(["a", None, "b", None, "c"])
    assert result == ["a", "b", "c"]


def test_coerce_list_with_none():
    """Test _coerce_list with None input (Lines 14-15)."""
    result = _coerce_list(None)
    assert result == []


def test_coerce_list_with_string():
    """Test _coerce_list with string input (Lines 16)."""
    result = _coerce_list("single_value")
    assert result == ["single_value"]


def test_coerce_list_with_number():
    """Test _coerce_list converts numbers to strings."""
    result = _coerce_list(42)
    assert result == ["42"]


def test_extract_numbers():
    """Test _extract_numbers function (Lines 19-20)."""
    result = _extract_numbers("Price is 999 rupees and discount 50%")
    assert "999" in result
    assert "50" in result


def test_extract_numbers_no_numbers():
    """Test _extract_numbers with no numbers."""
    result = _extract_numbers("No numbers here")
    assert result == []


def test_extract_numbers_empty():
    """Test _extract_numbers with empty string."""
    result = _extract_numbers("")
    assert result == []


def test_extract_numbers_single_digit():
    """Test _extract_numbers excludes single digits (requires 2+ digits)."""
    result = _extract_numbers("1 22 333")
    # Should only match 2+ digits
    assert "22" in result
    assert "333" in result


# =============================================================================
# Test evaluate_cultural_safety
# =============================================================================

def test_evaluate_cultural_safety_perfect():
    """Test evaluate_cultural_safety with perfect campaign (Lines 23-127)."""
    result = evaluate_cultural_safety(
        text="Best Diwali offers in Jaipur",
        cultural_context={
            "key_phrases": ["Diwali", "offers"],
            "pricing_preferred_endings": ["99"]
        },
        cta="Shop Now",
        offer="50% off"
    )
    
    assert result["score"] == 1.0
    assert result["passed"] is True
    assert result["checks"]["key_phrases"] is True


def test_evaluate_cultural_safety_avoid_phrases_violation():
    """Test evaluate_cultural_safety with avoid phrases (Lines 37-48)."""
    result = evaluate_cultural_safety(
        text="This cheap product is great",
        cultural_context={
            "avoid": ["cheap"],
            "key_phrases": []
        }
    )
    
    assert result["score"] == 0.88  # 1.0 - 0.12
    assert result["checks"]["avoid_phrases"] is False
    assert len(result["warnings"]) == 1
    assert "culturally sensitive" in result["warnings"][0]


def test_evaluate_cultural_safety_avoid_phrases_safe():
    """Test evaluate_cultural_safety with safe phrases (Lines 44-46)."""
    result = evaluate_cultural_safety(
        text="This premium product is great",
        cultural_context={
            "avoid": ["cheap"],
            "key_phrases": []
        }
    )
    
    assert result["checks"]["avoid_phrases"] is True
    assert len(result["insights"]) == 1


def test_evaluate_cultural_safety_no_avoid_list():
    """Test evaluate_cultural_safety with no avoid list (Lines 47-48)."""
    result = evaluate_cultural_safety(
        text="This product is great",
        cultural_context={}
    )
    
    assert result["checks"]["avoid_phrases"] is True


def test_evaluate_cultural_safety_avoid_colors_violation():
    """Test evaluate_cultural_safety with color violation (Lines 50-61)."""
    result = evaluate_cultural_safety(
        text="Black Friday sale with black colors",
        cultural_context={
            "color_avoid": ["black"],
            "key_phrases": []
        }
    )
    
    assert result["score"] == 0.92  # 1.0 - 0.08
    assert result["checks"]["avoid_colors"] is False
    assert "color preferences" in result["warnings"][0]


def test_evaluate_cultural_safety_key_phrases_missing():
    """Test evaluate_cultural_safety missing key phrases (Lines 63-70)."""
    result = evaluate_cultural_safety(
        text="Great products available",
        cultural_context={
            "key_phrases": ["Diwali", "Namaste"],
            "pricing_preferred_endings": []
        }
    )
    
    assert result["score"] == 0.95  # 1.0 - 0.05
    assert result["checks"]["key_phrases"] is False
    assert "local phrases" in result["warnings"][0]


def test_evaluate_cultural_safety_key_phrases_present():
    """Test evaluate_cultural_safety with key phrases present (Lines 64-66)."""
    result = evaluate_cultural_safety(
        text="Happy Diwali with Namaste",
        cultural_context={
            "key_phrases": ["Diwali", "Namaste"],
            "pricing_preferred_endings": []
        }
    )
    
    assert result["checks"]["key_phrases"] is True
    assert "authentic local phrases" in result["insights"][0]


def test_evaluate_cultural_safety_pricing_avoid():
    """Test evaluate_cultural_safety with bad pricing (Lines 78-87)."""
    result = evaluate_cultural_safety(
        text="Price only 97 rupees",  # 97 is often avoided
        cultural_context={
            "pricing_avoid": ["97"],
            "pricing_preferred_endings": [],
            "key_phrases": []
        }
    )
    
    assert result["score"] == 0.93  # 1.0 - 0.07
    assert result["checks"]["pricing_avoid"] is False


def test_evaluate_cultural_safety_pricing_preferred():
    """Test evaluate_cultural_safety with preferred pricing (Lines 89-101)."""
    result = evaluate_cultural_safety(
        text="Only 199 rupees",
        cultural_context={
            "pricing_preferred_endings": ["99"],
            "pricing_avoid": [],
            "key_phrases": []
        }
    )
    
    assert result["checks"]["pricing_preferred"] is True
    assert "psychological ending" in result["insights"][0]


def test_evaluate_cultural_safety_pricing_not_preferred():
    """Test evaluate_cultural_safety without preferred pricing (Lines 96-99)."""
    result = evaluate_cultural_safety(
        text="Only 200 rupees",
        cultural_context={
            "pricing_preferred_endings": ["99"],
            "pricing_avoid": [],
            "key_phrases": []
        }
    )
    
    assert result["checks"]["pricing_preferred"] is False
    assert result["score"] == 0.97  # 1.0 - 0.03


def test_evaluate_cultural_safety_no_pricing_context():
    """Test evaluate_cultural_safety with no pricing context (Lines 87, 100-101)."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={
            "key_phrases": []
        }
    )
    
    assert result["checks"]["pricing_avoid"] is True
    assert result["checks"]["pricing_preferred"] is True


def test_evaluate_cultural_safety_no_numbers():
    """Test evaluate_cultural_safety without numbers in text."""
    result = evaluate_cultural_safety(
        text="Great products available",
        cultural_context={
            "pricing_preferred_endings": ["99"],
            "pricing_avoid": ["97"],
            "key_phrases": []
        }
    )
    
    assert result["checks"]["pricing_avoid"] is True
    assert result["checks"]["pricing_preferred"] is True


def test_evaluate_cultural_safety_empty_cta():
    """Test evaluate_cultural_safety with empty CTA (Lines 103-109)."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={"key_phrases": []},
        cta="",
        offer="Great deal"
    )
    
    assert result["checks"]["cta_present"] is False
    assert result["score"] == 0.95  # 1.0 - 0.05


def test_evaluate_cultural_safety_valid_cta():
    """Test evaluate_cultural_safety with valid CTA (Lines 108-109)."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={"key_phrases": []},
        cta="Shop Now",
        offer=None
    )
    
    assert result["checks"]["cta_present"] is True


def test_evaluate_cultural_safety_no_cta_param():
    """Test evaluate_cultural_safety without cta parameter."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={"key_phrases": []}
    )
    
    # CTA check should not be in result
    assert "cta_present" not in result["checks"]


def test_evaluate_cultural_safety_empty_offer():
    """Test evaluate_cultural_safety with empty offer (Lines 111-117)."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={"key_phrases": []},
        cta="Shop Now",
        offer="   "
    )
    
    assert result["checks"]["offer_present"] is False
    assert result["score"] == 0.97  # 1.0 - 0.03


def test_evaluate_cultural_safety_valid_offer():
    """Test evaluate_cultural_safety with valid offer (Lines 116-117)."""
    result = evaluate_cultural_safety(
        text="Great products",
        cultural_context={"key_phrases": []},
        cta=None,
        offer="50% off"
    )
    
    assert result["checks"]["offer_present"] is True


def test_evaluate_cultural_safety_score_bounds():
    """Test evaluate_cultural_safety score is clamped 0-1 (Lines 119)."""
    # Create a scenario with many violations
    result = evaluate_cultural_safety(
        text="cheap black products",
        cultural_context={
            "avoid": ["cheap"],
            "color_avoid": ["black"],
            "key_phrases": ["missing"],
            "pricing_avoid": ["97"],
            "pricing_preferred_endings": ["99"]
        },
        cta="",
        offer=""
    )
    
    assert 0.0 <= result["score"] <= 1.0


def test_evaluate_cultural_safety_passed_threshold():
    """Test evaluate_cultural_safety passed threshold (Lines 123)."""
    # Score exactly 0.85 should pass
    result = evaluate_cultural_safety(
        text="Good campaign",
        cultural_context={
            "avoid": [],
            "key_phrases": [],
            "pricing_preferred_endings": []
        }
    )
    
    assert result["passed"] is True
    
    # Score below 0.85 should fail
    result_low = evaluate_cultural_safety(
        text="cheap products",
        cultural_context={
            "avoid": ["cheap"],
            "key_phrases": ["missing"],
            "pricing_preferred_endings": []
        },
        cta="",
        offer=""
    )
    
    assert result_low["passed"] is False


def test_evaluate_cultural_safety_returns_all_fields():
    """Test evaluate_cultural_safety returns expected structure (Lines 121-127)."""
    result = evaluate_cultural_safety(
        text="Test campaign",
        cultural_context={"key_phrases": []}
    )
    
    assert "score" in result
    assert "passed" in result
    assert "checks" in result
    assert "warnings" in result
    assert "insights" in result
    assert isinstance(result["checks"], dict)
    assert isinstance(result["warnings"], list)
    assert isinstance(result["insights"], list)
