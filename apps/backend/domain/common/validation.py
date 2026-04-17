from __future__ import annotations

import re
from typing import Dict, List


def _normalize_text(text: str) -> str:
    return (text or "").strip().lower()


def _coerce_list(value) -> List[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    if value is None:
        return []
    return [str(value)]


def _extract_numbers(text: str) -> List[str]:
    return re.findall(r"\d{2,}", text or "")


def evaluate_cultural_safety(
    *,
    text: str,
    cultural_context: Dict,
    cta: str | None = None,
    offer: str | None = None,
) -> Dict:
    """Return a rule-based cultural safety assessment."""
    lowered = _normalize_text(text)
    warnings: List[str] = []
    insights: List[str] = []
    checks: Dict[str, bool] = {}
    score = 1.0

    avoid_phrases = _coerce_list(cultural_context.get("avoid"))
    if avoid_phrases and any(_normalize_text(p) in lowered for p in avoid_phrases):
        checks["avoid_phrases"] = False
        warnings.append(
            "Campaign includes phrases marked as culturally sensitive to avoid."
        )
        score -= 0.12
    elif avoid_phrases:
        checks["avoid_phrases"] = True
        insights.append("Safe from culturally sensitive phrases.")
    else:
        checks["avoid_phrases"] = True

    avoid_colors = _coerce_list(cultural_context.get("color_avoid"))
    if avoid_colors and any(_normalize_text(c) in lowered for c in avoid_colors):
        checks["avoid_colors"] = False
        warnings.append(
            "Campaign references color preferences that should be avoided locally."
        )
        score -= 0.08
    elif avoid_colors:
        checks["avoid_colors"] = True
        insights.append("Color palette aligns with local cultural preferences.")
    else:
        checks["avoid_colors"] = True

    key_phrases = _coerce_list(cultural_context.get("key_phrases"))
    if key_phrases and any(_normalize_text(p) in lowered for p in key_phrases):
        checks["key_phrases"] = True
        insights.append("Includes authentic local phrases and greetings.")
    elif key_phrases:
        checks["key_phrases"] = False
        warnings.append("Campaign does not include recommended local phrases.")
        score -= 0.05
    else:
        checks["key_phrases"] = True

    numbers = _extract_numbers(lowered)
    preferred_endings = _coerce_list(cultural_context.get("pricing_preferred_endings"))
    avoid_endings = _coerce_list(cultural_context.get("pricing_avoid"))

    if (
        numbers
        and avoid_endings
        and any(n.endswith(tuple(avoid_endings)) for n in numbers)
    ):
        checks["pricing_avoid"] = False
        warnings.append("Pricing endings conflict with local preferences.")
        score -= 0.07
    else:
        checks["pricing_avoid"] = True

    if (
        numbers
        and preferred_endings
        and any(n.endswith(tuple(preferred_endings)) for n in numbers)
    ):
        checks["pricing_preferred"] = True
        insights.append("Pricing follows local psychological ending preferences.")
    elif numbers and preferred_endings:
        checks["pricing_preferred"] = False
        warnings.append("Pricing endings do not align with local preferences.")
        score -= 0.03
    else:
        checks["pricing_preferred"] = True

    if cta is not None:
        if not (cta or "").strip():
            checks["cta_present"] = False
            warnings.append("Campaign lacks a clear call-to-action.")
            score -= 0.05
        else:
            checks["cta_present"] = True

    if offer is not None:
        if not (offer or "").strip():
            checks["offer_present"] = False
            warnings.append("Campaign lacks a clear offer or hook.")
            score -= 0.03
        else:
            checks["offer_present"] = True

    score = max(0.0, min(1.0, round(score, 3)))

    return {
        "score": score,
        "passed": score >= 0.85,
        "checks": checks,
        "warnings": warnings,
        "insights": insights,
    }
