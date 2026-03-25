"""Targeted coverage for services/validation.py (currently 9%)."""
import pytest
from backend.services.validation import (
    evaluate_cultural_safety,
    _normalize_text,
    _coerce_list,
    _extract_numbers
)


class TestValidationCoverage:

    def test_normalize_text(self):
        assert _normalize_text("HELLO") == "hello"
        assert _normalize_text(None) == ""
        assert _normalize_text("  trimmed  ") == "  trimmed  "  # leading/trailing spaces preserved by .lower()

    def test_coerce_list_variety(self):
        assert _coerce_list(["a", None, "b"]) == ["a", "b"]
        assert _coerce_list("single") == ["single"]
        assert _coerce_list(None) == []
        assert _coerce_list(123) == ["123"]

    def test_extract_numbers(self):
        assert _extract_numbers("Price is 999 and 50") == ["999", "50"]
        assert _extract_numbers("abc") == []
        assert _extract_numbers(None) == []

    def test_evaluate_cultural_safety_avoid_phrases(self):
        context = {"avoid": ["forbidden phrase"]}
        result = evaluate_cultural_safety(
            text="This contains a FORBIDDEN PHRASE.",
            cultural_context=context
        )
        assert result["score"] < 1.0
        assert result["passed"] is False or result["score"] < 0.9
        assert any("forbidden phrase" in w.lower() or "avoid" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_avoid_colors(self):
        context = {"color_avoid": ["black"]}
        result = evaluate_cultural_safety(
            text="We use black themes.",
            cultural_context=context
        )
        assert result["score"] < 1.0
        assert any("color" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_key_phrases(self):
        context = {"key_phrases": ["namaste"]}
        result = evaluate_cultural_safety(
            text="Namaste customers!",
            cultural_context=context
        )
        assert result["score"] == 1.0
        assert any("authentic" in i.lower() for i in result["insights"])

    def test_evaluate_cultural_safety_no_key_phrases(self):
        context = {"key_phrases": ["namaste"]}
        result = evaluate_cultural_safety(
            text="Hello customers!",
            cultural_context=context
        )
        assert result["score"] < 1.0
        assert any("recommended local phrases" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_pricing_avoid(self):
        context = {"pricing_avoid": ["4"]}
        # 9994 ends in 4
        result = evaluate_cultural_safety(
            text="Only 9994 rupees!",
            cultural_context=context
        )
        assert result["score"] < 1.0
        assert any("pricing endings conflict" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_pricing_preferred(self):
        context = {"pricing_preferred_endings": ["99"]}
        result = evaluate_cultural_safety(
            text="Only 199 rupees!",
            cultural_context=context
        )
        assert "pricing_preferred" in result["insights"] or any("psychological" in i.lower() for i in result["insights"])

    def test_evaluate_cultural_safety_pricing_not_preferred(self):
        context = {"pricing_preferred_endings": ["99"]}
        result = evaluate_cultural_safety(
            text="Only 150 rupees!",
            cultural_context=context
        )
        assert any("not align with local preferences" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_cta_offer(self):
        result = evaluate_cultural_safety(
            text="Great campaign.",
            cultural_context={},
            cta="",
            offer="   "
        )
        assert result["score"] < 1.0
        assert any("clear call-to-action" in w.lower() for w in result["warnings"])
        assert any("clear offer or hook" in w.lower() for w in result["warnings"])

    def test_evaluate_cultural_safety_cta_offer_none(self):
        # Should not warn if None
        result = evaluate_cultural_safety(
            text="Great campaign.",
            cultural_context={},
            cta=None,
            offer=None
        )
        assert result["score"] == 1.0
        assert not result["warnings"]
