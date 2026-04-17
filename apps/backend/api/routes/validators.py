from __future__ import annotations

import re
from typing import Iterable, List

from fastapi import HTTPException

from backend.core.config.loader import load_cities, load_festivals
from backend.core.config.settings import get_settings

settings = get_settings()

_ALLOWED_BUSINESS_TYPES = {item.lower() for item in settings.target_business_types}
_ALLOWED_LANGUAGES = {item.lower() for item in settings.target_languages} | {"english"}
_ALLOWED_CHANNELS = {"whatsapp", "sms"}


def normalize_key(value: str) -> str:
    return (value or "").strip().lower()


def validate_city(city: str) -> str:
    city_key = normalize_key(city)
    cities = load_cities()
    if not city_key or city_key not in cities:
        raise HTTPException(status_code=400, detail="Unsupported city.")
    return city_key


def validate_business_type(business_type: str) -> str:
    business_key = normalize_key(business_type)
    if not business_key or business_key not in _ALLOWED_BUSINESS_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported business type.")
    return business_key


def normalize_festival_key(festival: str) -> str:
    festival_key = normalize_key(festival)
    # Strip year suffix like _2024
    festival_key = re.sub(r"_\d{4}$", "", festival_key)
    return festival_key


def validate_festival(festival: str) -> str:
    festival_key = normalize_festival_key(festival)
    festivals = load_festivals()
    if not festival_key or festival_key not in festivals:
        raise HTTPException(status_code=400, detail="Unsupported festival.")
    return festival_key


def validate_languages(languages: Iterable[str]) -> List[str]:
    normalized = [
        normalize_key(lang) for lang in (languages or []) if normalize_key(lang)
    ]
    if not normalized:
        normalized = ["hindi"]
    invalid = [lang for lang in normalized if lang not in _ALLOWED_LANGUAGES]
    if invalid:
        raise HTTPException(status_code=400, detail="Unsupported language.")
    return list(dict.fromkeys(normalized))


def validate_channels(channels: Iterable[str]) -> List[str]:
    normalized = [
        normalize_key(channel) for channel in (channels or []) if normalize_key(channel)
    ]
    if not normalized:
        normalized = ["whatsapp"]
    invalid = [channel for channel in normalized if channel not in _ALLOWED_CHANNELS]
    if invalid:
        raise HTTPException(status_code=400, detail="Unsupported channel.")
    return list(dict.fromkeys(normalized))
