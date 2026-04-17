from __future__ import annotations

import json
import logging
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.core.config.loader import load_cities, load_festivals
from backend.core.security.validation import evaluate_cultural_safety

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "ground_truth" / "expert_campaigns.jsonl"


def _normalize_key(value: str) -> str:
    return (value or "").strip().lower()


def _normalize_festival(value: str) -> str:
    festival_key = _normalize_key(value)
    return festival_key.split("_")[0] if festival_key else festival_key


def _build_cultural_context(city_key: str) -> Dict[str, Any]:
    cities = load_cities()
    city_obj = cities.get(city_key, {}) if isinstance(cities, dict) else {}
    cultural = city_obj.get("cultural_context") if isinstance(city_obj, dict) else {}
    if not isinstance(cultural, dict):
        cultural = {}

    comms = (
        cultural.get("communication_style", {})
        if isinstance(cultural.get("communication_style", {}), dict)
        else {}
    )
    pricing = (
        cultural.get("pricing_psychology", {})
        if isinstance(cultural.get("pricing_psychology", {}), dict)
        else {}
    )
    colors = (
        cultural.get("color_preferences", {})
        if isinstance(cultural.get("color_preferences", {}), dict)
        else {}
    )

    return {
        "tone": comms.get("tone", ""),
        "formality": comms.get("formality", ""),
        "key_phrases": comms.get("key_phrases", []),
        "avoid": comms.get("avoid", []),
        "pricing_preferred_endings": pricing.get("preferred_endings", []),
        "pricing_avoid": pricing.get("avoid", []),
        "color_auspicious": colors.get("auspicious", []),
        "color_avoid": colors.get("avoid", []),
        "timing_preferences": cultural.get("timing_preferences", {}),
    }


def cultural_safety_score(
    *,
    text: str,
    city: str,
    cta: Optional[str] = None,
    offer: Optional[str] = None,
) -> Dict[str, Any]:
    city_key = _normalize_key(city)
    return evaluate_cultural_safety(
        text=(text or "").strip(),
        cultural_context=_build_cultural_context(city_key),
        cta=cta,
        offer=offer,
    )


def load_expert_campaigns() -> List[Dict[str, Any]]:
    if not DATA_PATH.exists():
        logger.warning(f"Expert campaigns data file not found: {DATA_PATH}")
        return []
    campaigns: List[Dict[str, Any]] = []
    for line in DATA_PATH.read_text(encoding="utf-8").splitlines():
        payload = line.strip()
        if not payload:
            continue
        try:
            record = json.loads(payload)
        except json.JSONDecodeError as e:
            logger.debug(f"Skipping invalid JSON line: {e}")
            continue
        if isinstance(record, dict):
            campaigns.append(record)
    logger.info(f"Loaded {len(campaigns)} expert campaigns from {DATA_PATH}")
    return campaigns


def _matches_filters(
    example: Dict[str, Any],
    city: str,
    festival: str,
    business_type: str,
    language: str,
) -> bool:
    return (
        _normalize_key(example.get("city", "")) == city
        and _normalize_festival(example.get("festival", "")) == festival
        and _normalize_key(example.get("business_type", "")) == business_type
        and _normalize_key(example.get("language", "")) == language
    )


def compare_campaign_to_experts(
    *,
    text: str,
    city: str,
    festival: str,
    business_type: str,
    language: str,
    cta: Optional[str] = None,
    offer: Optional[str] = None,
    expert_examples: Optional[List[Dict[str, Any]]] = None,
    exclude_id: Optional[str] = None,
) -> Dict[str, Any]:
    normalized_text = (text or "").strip()
    city_key = _normalize_key(city)
    festival_key = _normalize_festival(festival)
    business_key = _normalize_key(business_type)
    language_key = _normalize_key(language)

    warnings: List[str] = []
    examples = (
        expert_examples if expert_examples is not None else load_expert_campaigns()
    )
    if not examples:
        return {
            "similarity_score": 0.0,
            "best_match": {
                "id": None,
                "text": "",
                "city": None,
                "festival": None,
                "business_type": None,
                "language": None,
                "source": None,
            },
            "matched_examples": 0,
            "cultural_safety": evaluate_cultural_safety(
                text=normalized_text,
                cultural_context=_build_cultural_context(city_key),
                cta=cta,
                offer=offer,
            ),
            "warnings": ["No expert campaigns available for comparison."],
        }

    filtered = [
        example
        for example in examples
        if _matches_filters(example, city_key, festival_key, business_key, language_key)
    ]
    if not filtered:
        warnings.append("No expert campaigns matched filters; using full dataset.")
        filtered = examples

    best_match: Dict[str, Any] = {}
    best_score = -1.0
    for example in filtered:
        if exclude_id and example.get("id") == exclude_id:
            continue
        candidate_text = str(example.get("text", "")).strip()
        if not candidate_text:
            continue
        score = SequenceMatcher(
            None, normalized_text.lower(), candidate_text.lower()
        ).ratio()
        if score > best_score:
            best_score = score
            best_match = example

    if best_score < 0:
        best_score = 0.0
        warnings.append("No valid expert text found for comparison.")

    if best_score < 0.6:
        warnings.append("Low similarity to expert dataset. Consider revising copy.")

    cultural_context = _build_cultural_context(city_key)
    cultural_safety = evaluate_cultural_safety(
        text=normalized_text,
        cultural_context=cultural_context,
        cta=cta,
        offer=offer,
    )

    # Ensure best_match always has expected fields
    return {
        "similarity_score": round(best_score, 3),
        "best_match": {
            "id": best_match.get("id") if best_match else None,
            "text": best_match.get("text", "") if best_match else "",
            "city": best_match.get("city") if best_match else None,
            "festival": best_match.get("festival") if best_match else None,
            "business_type": best_match.get("business_type") if best_match else None,
            "language": best_match.get("language") if best_match else None,
            "source": best_match.get("source") if best_match else None,
        },
        "matched_examples": len(filtered),
        "cultural_safety": cultural_safety,
        "warnings": warnings,
    }
