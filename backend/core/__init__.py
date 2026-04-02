"""
Shared validators and validation utilities.

2026 Architecture: Re-exports from domain layer to maintain backward compatibility.
The actual implementation has moved to backend.domain to break circular imports.
Service layer can now safely import from domain/ without creating api->di->services->core cycles.
"""

from __future__ import annotations

# 2026 FIX: Re-export from domain layer to break circular dependencies
# The domain layer has NO imports from services/api/di layers
from backend.domain.validators import (
    ValidationError,
    validate_business_type,
    validate_channels,
    validate_city,
    validate_festival,
    validate_languages,
    normalize_key,
    normalize_festival_key,
)

# For backward compatibility, also expose the original function signatures
# that use config_loader (these will be deprecated in Phase 3)
from backend.services.config_loader import load_cities, load_festivals
from config.settings import get_settings

settings = get_settings()

_ALLOWED_BUSINESS_TYPES = {item.lower() for item in settings.target_business_types}
_ALLOWED_LANGUAGES = {item.lower() for item in settings.target_languages} | {"english"}
_ALLOWED_CHANNELS = {"whatsapp", "sms"}


def _validate_city_with_config(city: str) -> str:
    """Legacy validator that uses config_loader (deprecated, use domain.validate_city)."""
    city_key = normalize_key(city)
    cities = load_cities()
    if not city_key or city_key not in cities:
        raise ValidationError("Unsupported city.")
    return city_key


def _validate_festival_with_config(festival: str) -> str:
    """Legacy validator that uses config_loader (deprecated, use domain.validate_festival)."""
    festival_key = normalize_festival_key(festival)
    festivals = load_festivals()
    if not festival_key or festival_key not in festivals:
        raise ValidationError("Unsupported festival.")
    return festival_key


__all__ = [
    # Domain exports (preferred)
    "ValidationError",
    "validate_business_type",
    "validate_channels",
    "validate_city",
    "validate_festival",
    "validate_languages",
    "normalize_key",
    "normalize_festival_key",
    # Legacy exports (deprecated)
    "load_cities",
    "load_festivals",
]
