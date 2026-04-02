"""
Domain layer validators - Pure business logic with no external dependencies.

This module contains validation logic that is independent of infrastructure concerns.
It can be imported by any layer without creating circular dependencies.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Set

# 2026 FIX: Domain layer has NO imports from services/api/di layers
# This breaks the circular dependency chain:
# api -> di -> registry -> services -> core (validators) -> config_loader -> di

# Business rules defined as constants (no external config loading)
_DEFAULT_CITIES: Set[str] = {
    "delhi", "mumbai", "bangalore", "hyderabad", "ahmedabad",
    "chennai", "kolkata", "surat", "pune", "jaipur",
    "lucknow", "kanpur", "nagpur", "indore", "thane",
    "bhopal", "visakhapatnam", "vadodara", "firozabad", "ludhiana",
    "patna", "agra", "nashik", "faridabad", "meerut",
    "rajkot", "kalyan", "vasai", "varanasi", "srinagar",
    "aurangabad", "dhanbad", "amritsar", "navi mumbai", "allahabad",
    "ranchi", "howrah", "coimbatore", "jabalpur", "gwalior",
    "vijayawada", "jodhpur", "madurai", "raipur", "kota",
    "guwahati", "chandigarh", "solapur", "hubli", "tiruchirappalli",
    "tiruppur", "gorakhpur", "mysore", "trivandrum", "bareilly",
    "kozhikode", "salem", "tirunelveli", "malappuram", "thoothukudi",
    "ujjain", "bhubaneswar", "kochi", "jamshedpur", "guntur",
}

_DEFAULT_FESTIVALS: Set[str] = {
    "diwali", "holi", "eid", "christmas", "durga puja",
    "ganesh chaturthi", "navratri", "dussehra", "janmashtami",
    "shivaratri", "pongal", "onam", "bihu", "baisakhi",
    "raksha bandhan", "karwa chauth", "teej", "lohri",
    "makar sankranti", "gudi padwa", "ugadi", "vishu",
    "new year", "independence day", "republic day", "gandhi jayanti",
}

_DEFAULT_BUSINESS_TYPES: Set[str] = {
    "retail", "food", "fashion", "electronics", "services",
    "healthcare", "education", "automotive", "entertainment",
    "travel", "hospitality", "finance", "real estate", "technology",
}

_DEFAULT_LANGUAGES: Set[str] = {"hindi", "english", "tamil", "telugu", "marathi", "gujarati", "bengali", "kannada", "malayalam", "punjabi", "urdu"}
_ALLOWED_CHANNELS: Set[str] = {"whatsapp", "sms"}


def normalize_key(value: str) -> str:
    """Normalize a string key (lowercase, strip whitespace)."""
    return (value or "").strip().lower()


def normalize_festival_key(festival: str) -> str:
    """Normalize festival key and strip year suffix."""
    festival_key = normalize_key(festival)
    # Strip year suffix like _2024
    festival_key = re.sub(r"_\d{4}$", "", festival_key)
    return festival_key


# Validation functions - pure business logic

class ValidationError(ValueError):
    """Domain-level validation error."""
    pass


def validate_city(city: str, allowed_cities: Set[str] | None = None) -> str:
    """
    Validate a city name against allowed cities.
    
    Args:
        city: The city name to validate
        allowed_cities: Optional set of allowed cities (defaults to _DEFAULT_CITIES)
    
    Returns:
        Normalized city key
    
    Raises:
        ValidationError: If city is not supported
    """
    city_key = normalize_key(city)
    cities = allowed_cities or _DEFAULT_CITIES
    if not city_key or city_key not in cities:
        raise ValidationError(f"Unsupported city: {city}")
    return city_key


def validate_festival(festival: str, allowed_festivals: Set[str] | None = None) -> str:
    """
    Validate a festival name against allowed festivals.
    
    Args:
        festival: The festival name to validate
        allowed_festivals: Optional set of allowed festivals (defaults to _DEFAULT_FESTIVALS)
    
    Returns:
        Normalized festival key
    
    Raises:
        ValidationError: If festival is not supported
    """
    festival_key = normalize_festival_key(festival)
    festivals = allowed_festivals or _DEFAULT_FESTIVALS
    if not festival_key or festival_key not in festivals:
        raise ValidationError(f"Unsupported festival: {festival}")
    return festival_key


def validate_business_type(business_type: str, allowed_types: Set[str] | None = None) -> str:
    """
    Validate a business type.
    
    Args:
        business_type: The business type to validate
        allowed_types: Optional set of allowed types (defaults to _DEFAULT_BUSINESS_TYPES)
    
    Returns:
        Normalized business type key
    
    Raises:
        ValidationError: If business type is not supported
    """
    business_key = normalize_key(business_type)
    allowed = allowed_types or _DEFAULT_BUSINESS_TYPES
    if not business_key or business_key not in allowed:
        raise ValidationError(f"Unsupported business type: {business_type}")
    return business_key


def validate_languages(
    languages: Iterable[str],
    allowed_languages: Set[str] | None = None,
    default: str = "hindi"
) -> List[str]:
    """
    Validate and normalize language codes.
    
    Args:
        languages: Iterable of language codes
        allowed_languages: Optional set of allowed languages
        default: Default language if none provided
    
    Returns:
        List of normalized, deduplicated language codes
    
    Raises:
        ValidationError: If any language is not supported
    """
    normalized = [
        normalize_key(lang) for lang in (languages or []) if normalize_key(lang)
    ]
    if not normalized:
        normalized = [default]
    
    allowed = allowed_languages or _DEFAULT_LANGUAGES
    invalid = [lang for lang in normalized if lang not in allowed]
    if invalid:
        raise ValidationError(f"Unsupported languages: {invalid}")
    
    # Remove duplicates while preserving order
    return list(dict.fromkeys(normalized))


def validate_channels(
    channels: Iterable[str],
    allowed_channels: Set[str] | None = None,
    default: str = "whatsapp"
) -> List[str]:
    """
    Validate and normalize communication channels.
    
    Args:
        channels: Iterable of channel names
        allowed_channels: Optional set of allowed channels
        default: Default channel if none provided
    
    Returns:
        List of normalized, deduplicated channel names
    
    Raises:
        ValidationError: If any channel is not supported
    """
    normalized = [
        normalize_key(channel) for channel in (channels or []) if normalize_key(channel)
    ]
    if not normalized:
        normalized = [default]
    
    allowed = allowed_channels or _ALLOWED_CHANNELS
    invalid = [channel for channel in normalized if channel not in allowed]
    if invalid:
        raise ValidationError(f"Unsupported channels: {invalid}")
    
    return list(dict.fromkeys(normalized))
