"""Shared test data fixtures - Eliminates "Mumbai Pattern" redundancy.

This module provides centralized test data fixtures to replace hardcoded
dictionaries like {"city": "mumbai"} repeated across 100+ test files.
"""

import pytest
from typing import Dict, Any, List


# ============================================================================
# CITY FIXTURES - Replaces hardcoded {"city": "mumbai"} pattern
# ============================================================================

@pytest.fixture
def city_mumbai() -> str:
    """Primary test city - Mumbai (most populous Indian city)."""
    return "mumbai"


@pytest.fixture
def city_delhi() -> str:
    """Secondary test city - Delhi (capital)."""
    return "delhi"


@pytest.fixture
def city_bangalore() -> str:
    """Tertiary test city - Bangalore (tech hub)."""
    return "bangalore"


@pytest.fixture
def city_jaipur() -> str:
    """Test city - Jaipur (heritage)."""
    return "jaipur"


@pytest.fixture
def cities_all() -> List[str]:
    """All standard test cities."""
    return ["mumbai", "delhi", "bangalore", "jaipur", "chennai", "kolkata", "pune"]


# ============================================================================
# CAMPAIGN PAYLOAD FIXTURES - Replaces duplicate campaign dicts
# ============================================================================

@pytest.fixture
def campaign_payload_minimal(city_mumbai: str) -> Dict[str, Any]:
    """Minimal valid campaign payload."""
    return {
        "city": city_mumbai,
        "business_type": "jewelry",
        "language": "hi",
    }


@pytest.fixture
def campaign_payload_full(city_mumbai: str) -> Dict[str, Any]:
    """Full campaign payload with all fields."""
    return {
        "city": city_mumbai,
        "business_type": "jewelry",
        "language": "hi",
        "channels": ["whatsapp", "sms"],
        "budget": 50000,
        "target_audience": "women_25_45",
    }


@pytest.fixture
def campaign_payload_festival_diwali(city_mumbai: str) -> Dict[str, Any]:
    """Campaign payload for Diwali festival."""
    return {
        "city": city_mumbai,
        "business_type": "jewelry",
        "language": "hi",
        "festival": "diwali",
        "channels": ["whatsapp", "email"],
    }


# ============================================================================
# BUSINESS TYPE FIXTURES
# ============================================================================

@pytest.fixture
def business_type_retail() -> str:
    """Retail business type."""
    return "retail"


@pytest.fixture
def business_type_jewelry() -> str:
    """Jewelry business type."""
    return "jewelry"


@pytest.fixture
def business_type_restaurant() -> str:
    """Restaurant business type."""
    return "restaurant"


@pytest.fixture
def business_types_common() -> List[str]:
    """Common business types for testing."""
    return ["retail", "jewelry", "restaurant", "grocery", "electronics"]


# ============================================================================
# USER/PERSONA FIXTURES
# ============================================================================

@pytest.fixture
def user_payload_basic() -> Dict[str, Any]:
    """Basic user payload."""
    return {
        "user_id": "test_user_001",
        "email": "test@example.com",
        "role": "business_owner",
    }


@pytest.fixture
def persona_small_business() -> Dict[str, Any]:
    """Small business owner persona."""
    return {
        "user_id": "sme_owner_001",
        "business_size": "small",
        "annual_revenue": 5000000,
        "primary_channel": "whatsapp",
    }
