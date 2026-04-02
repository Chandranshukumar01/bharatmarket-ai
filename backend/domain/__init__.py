"""
Domain layer - Pure business logic and validation.

This package contains business rules and validation logic that is independent
of infrastructure concerns (databases, APIs, external services).

Key principle: Domain layer has NO dependencies on other backend layers.
This breaks circular dependency chains and enables independent testing.
"""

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

__all__ = [
    "ValidationError",
    "validate_business_type",
    "validate_channels",
    "validate_city",
    "validate_festival",
    "validate_languages",
    "normalize_key",
    "normalize_festival_key",
]
