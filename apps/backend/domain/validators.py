"""
Domain layer validators - Pure business logic with no external dependencies.
"""

from __future__ import annotations

import re
from typing import Set

_DEFAULT_CITIES: Set[str] = {
    "delhi",
    "mumbai",
    "bangalore",
    "hyderabad",
    "ahmedabad",
    "chennai",
    "kolkata",
    "surat",
    "pune",
    "jaipur",
    "lucknow",
    "kanpur",
    "nagpur",
    "indore",
    "thane",
    "bhopal",
    "visakhapatnam",
    "vadodara",
    "firozabad",
    "ludhiana",
    "patna",
    "agra",
    "nashik",
    "faridabad",
    "meerut",
    "rajkot",
    "kalyan",
    "vasai",
    "varanasi",
    "srinagar",
    "aurangabad",
    "dhanbad",
    "amritsar",
    "navi mumbai",
    "allahabad",
    "ranchi",
    "howrah",
    "coimbatore",
    "jabalpur",
    "gwalior",
    "vijayawada",
    "jodhpur",
    "madurai",
    "raipur",
    "kota",
    "guwahati",
    "chandigarh",
    "solapur",
    "hubli",
    "tiruchirappalli",
    "tiruppur",
    "gorakhpur",
    "mysore",
    "trivandrum",
    "bareilly",
    "kozhikode",
    "salem",
    "tirunelveli",
    "malappuram",
    "thoothukudi",
    "ujjain",
    "bhubaneswar",
    "kochi",
    "jamshedpur",
    "guntur",
}

_DEFAULT_FESTIVALS: Set[str] = {
    "diwali",
    "holi",
    "eid",
    "christmas",
    "durga puja",
    "ganesh chaturthi",
    "navratri",
    "dussehra",
    "janmashtami",
    "shivaratri",
    "pongal",
    "onam",
    "bihu",
    "baisakhi",
    "raksha bandhan",
    "karwa chauth",
    "teej",
    "lohri",
    "makar sankranti",
    "gudi padwa",
    "ugadi",
    "vishu",
    "new year",
    "independence day",
    "republic day",
    "gandhi jayanti",
    "dhanteras",
}

_DEFAULT_BUSINESS_TYPES: Set[str] = {
    "retail",
    "food",
    "fashion",
    "electronics",
    "services",
    "healthcare",
    "education",
    "automotive",
    "entertainment",
    "travel",
    "hospitality",
    "finance",
    "real estate",
    "technology",
    "jewelry",
    "textiles",
}

_DEFAULT_LANGUAGES: Set[str] = {
    "hindi",
    "english",
    "tamil",
    "telugu",
    "marathi",
    "gujarati",
    "bengali",
    "kannada",
    "malayalam",
    "punjabi",
    "urdu",
}
_ALLOWED_CHANNELS: Set[str] = {"whatsapp", "sms"}


def normalize_key(value: str) -> str:
    return (value or "").strip().lower()


def normalize_festival_key(festival: str) -> str:
    festival_key = normalize_key(festival)
    festival_key = re.sub(r"_\d{4}$", "", festival_key)
    return festival_key.replace("_", " ")


class ValidationError(ValueError):
    pass


def validate_city(city: str, allowed_cities=None) -> str:
    city_key = normalize_key(city)
    cities = allowed_cities or _DEFAULT_CITIES
    if not city_key or city_key not in cities:
        raise ValidationError(f"Unsupported city: {city}")
    return city_key


def validate_festival(festival: str, allowed_festivals=None) -> str:
    festival_key = normalize_festival_key(festival)
    festivals = allowed_festivals or _DEFAULT_FESTIVALS
    if not festival_key or festival_key not in festivals:
        raise ValidationError(f"Unsupported festival: {festival}")
    return festival_key


def validate_business_type(business_type: str, allowed_types=None) -> str:
    business_key = normalize_key(business_type)
    allowed = allowed_types or _DEFAULT_BUSINESS_TYPES
    if not business_key or business_key not in allowed:
        raise ValidationError(f"Unsupported business type: {business_type}")
    return business_key


def validate_languages(languages, allowed_languages=None, default="hindi"):
    normalized = [
        normalize_key(lang) for lang in (languages or []) if normalize_key(lang)
    ]
    if not normalized:
        normalized = [default]
    allowed = allowed_languages or _DEFAULT_LANGUAGES
    invalid = [lang for lang in normalized if lang not in allowed]
    if invalid:
        raise ValidationError(f"Unsupported languages: {invalid}")
    return list(dict.fromkeys(normalized))


def validate_channels(channels, allowed_channels=None, default="whatsapp"):
    normalized = [normalize_key(ch) for ch in (channels or []) if normalize_key(ch)]
    if not normalized:
        normalized = [default]
    allowed = allowed_channels or _ALLOWED_CHANNELS
    invalid = [ch for ch in normalized if ch not in allowed]
    if invalid:
        raise ValidationError(f"Unsupported channels: {invalid}")
    return list(dict.fromkeys(normalized))


# ============================================================================
# Indian Business Compliance Validators
# Added: April 2026 - GST Act 2017, Income Tax Act 1961, DPDPA 2023
# ============================================================================


def validate_gst(gst_number: str) -> bool:
    """Validate Indian GST number. Format: 22AAAAA0000A1Z5"""
    if not gst_number or not isinstance(gst_number, str):
        return False
    gst_number = gst_number.strip().upper()
    if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", gst_number):
        return False
    return 1 <= int(gst_number[:2]) <= 37


def validate_pan(pan: str) -> bool:
    """Validate Indian PAN card. Format: AAAAA1234A"""
    if not pan or not isinstance(pan, str):
        return False
    return bool(re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", pan.strip().upper()))


def validate_phone(phone: str) -> bool:
    """Validate Indian mobile number (10 digits starting with 6-9)."""
    if not phone or not isinstance(phone, str):
        return False
    clean = re.sub(r"[\s\-\.]", "", phone)
    if clean.startswith("+91"):
        clean = clean[3:]
    elif clean.startswith("91") and len(clean) == 12:
        clean = clean[2:]
    if not re.match(r"^\d{10}$", clean):
        return False
    return clean[0] in "6789"


def validate_aadhaar(aadhaar: str) -> bool:
    """Validate Indian Aadhaar number (12 digits, not starting with 0 or 1)."""
    if not aadhaar or not isinstance(aadhaar, str):
        return False
    clean = re.sub(r"\s", "", aadhaar)
    if not re.match(r"^\d{12}$", clean):
        return False
    return clean[0] not in "01"


def validate_pincode(pincode: str) -> bool:
    """Validate Indian postal PIN code (6 digits, not starting with 0)."""
    if not pincode or not isinstance(pincode, str):
        return False
    pincode = pincode.strip()
    return bool(re.match(r"^[1-9]\d{5}$", pincode))


def validate_ifsc(ifsc: str) -> bool:
    """Validate Indian IFSC code. Format: AAAA0XXXXXX"""
    if not ifsc or not isinstance(ifsc, str):
        return False
    return bool(re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", ifsc.strip().upper()))
