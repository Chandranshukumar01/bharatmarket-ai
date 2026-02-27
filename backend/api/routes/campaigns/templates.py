"""Campaign templates endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from backend.api.routes.validators import validate_city, validate_festival
from backend.services.config_loader import load_cities, load_festivals
from config.settings import BUSINESS_CONFIG

router = APIRouter()


@router.get("/templates/{city}/{festival}")
async def get_templates(city: str, festival: str, language: str = "hindi"):
    """Get pre-built campaign templates for a city-festival combination."""
    city_key = validate_city(city)
    festival_key = validate_festival(festival)

    cities = load_cities()
    festivals = load_festivals()

    # Load city and festival data for template generation context
    city_data = cities.get(city_key, {})
    festival_data = festivals.get(festival_key, {})

    # Use festival date if available
    festival_date = festival_data.get("date", "") if festival_data else ""
    city_region = city_data.get("region", "") if city_data else ""

    # Generate templates based on config
    templates = []
    for biz_type, biz_data in list(BUSINESS_CONFIG.items())[:3]:
        peak_festivals = biz_data.get("peak_festivals", [])
        # Check if current festival is a peak festival for this business
        is_peak = festival_key in peak_festivals
        template = {
            "id": f"{festival_key}_{city_key}_{biz_type}",
            "business_type": biz_type,
            "language": language,
            "whatsapp_template": (
                f"🎉 {festival_key.replace('_', ' ').title()} special offer for "
                f"{city_key.title()}! Best deals on {biz_type}. Visit us today!"
            ),
            "sms_template": (
                f"{festival_key.title()} offer! {biz_type.title()} deals in "
                f"{city_key.title()}. Limited time!"
            ),
            "key_emotions": biz_data.get("key_emotions", []),
            "peak_festivals": peak_festivals,
            "is_peak_festival": is_peak,
            "festival_date": festival_date,
            "city_region": city_region,
        }
        templates.append(template)

    return {
        "city": city_key,
        "festival": festival_key,
        "language": language,
        "templates": templates,
        "total": len(templates),
    }
