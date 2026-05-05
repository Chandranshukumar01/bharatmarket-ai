"""Shared fixtures for prediction unit tests.

NO EXTERNAL DEPS - Mocks for TimeGPT, festivals, settings.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock


@pytest.fixture
def sample_festivals():
    """Sample festival data for testing."""
    return {
        "diwali": {
            "commercial_rating": 9,
            "regional_variations": {
                "mumbai": {
                    "avg_sales_uplift_percent": 50.0,
                    "demand_multiplier": 2.0,
                    "peak_shopping_window": [("diwali", 7)],
                    "top_categories": ["electronics", "clothing"],
                }
            },
            "business_insights": {
                "retail": {
                    "demand_multiplier": 2.5,
                    "key_products": ["diwali_lights", "sweets"],
                    "messaging_angle": "festive_deals",
                }
            },
        },
        "eidi": {
            "commercial_rating": 7,
            "regional_variations": {
                "delhi": {
                    "avg_sales_uplift_percent": 30.0,
                    "demand_multiplier": 1.5,
                    "peak_shopping_window": [("eidi", 3)],
                }
            },
            "business_insights": {
                "cafe": {
                    "demand_multiplier": 1.2,
                    "key_products": ["biryani", "kebabs"],
                }
            },
        },
    }


@pytest.fixture
def mock_timegpt_result():
    """Mock successful TimeGPT forecast result."""
    return {
        "expected_uplift_percent": 55.0,
        "forecast_mean": 1000.0,
        "model_used": "timegpt",
    }


@pytest.fixture
def mock_settings():
    """Mock settings with TimeGPT disabled."""
    settings = MagicMock()
    settings.enable_timegpt = False
    return settings


@pytest.fixture
def mock_settings_timegpt_enabled():
    """Mock settings with TimeGPT enabled."""
    settings = MagicMock()
    settings.enable_timegpt = True
    return settings


@pytest.fixture
def sample_prediction_input():
    """Sample prediction input parameters."""
    return {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "retail",
        "historical_avg_daily_sales": 5000.0,
    }
