"""Cultural validation endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.routes.validators import (
    validate_city,
    validate_festival,
    validate_languages,
)
from backend.services.config_loader import load_cities
from backend.services.validation import evaluate_cultural_safety
from .models import CulturalValidationRequest

router = APIRouter()


@router.post("/validate-cultural")
async def validate_cultural_safety_endpoint(request: CulturalValidationRequest):
    """Validate cultural appropriateness of campaign text.

    3-Tier Validation: Technical → Cultural → Compliance
    """
    city_key = validate_city(request.city)
    validate_festival(request.festival)
    validate_languages([request.language])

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

    cultural_context = {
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

    evaluation = evaluate_cultural_safety(
        text=request.text,
        cultural_context=cultural_context,
    )

    return {
        "score": evaluation.get("score", 0.0),
        "passed": evaluation.get("passed", False),
        "violations": evaluation.get("warnings", []),
        "suggestions": [],
        "checks": evaluation.get("checks", {}),
    }
