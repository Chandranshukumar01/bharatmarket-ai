import logging
from ..state import CampaignState
from backend.core.config.loader import load_cities, load_festivals

logger = logging.getLogger(__name__)

def cultural_adapter(state: CampaignState) -> CampaignState:
    """Retrieve cultural nuances using YAML configuration."""
    logger.info(f"Adapting for culture: {state['city']} - {state['language']}")

    cities = load_cities()
    city_key = (state.get("city") or "").lower()
    city_obj = cities.get(city_key, {}) if isinstance(cities, dict) else {}

    cultural = city_obj.get("cultural_context") if isinstance(city_obj, dict) else {}
    if not isinstance(cultural, dict):
        cultural = {}

    comms = cultural.get("communication_style", {})
    if not isinstance(comms, dict):
        comms = {}

    pricing = cultural.get("pricing_psychology", {})
    if not isinstance(pricing, dict):
        pricing = {}

    colors = cultural.get("color_preferences", {})
    if not isinstance(colors, dict):
        colors = {}

    state["cultural_context"] = {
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

    return state
