"""Deterministic AI outputs for reproducible testing.

These are NOT mocks - they are fixed outputs from real AI calls,
captured and used for deterministic test behavior.
"""

from typing import Dict, Any


# ============================================================================
# Campaign generation outputs (captured from Gemini)
# ============================================================================

DETERMINISTIC_CAMPAIGN_OUTPUTS = {
    "jaipur_retail_diwali": {
        "campaign_id": "camp_jaipur_001",
        "content": "🎉 This Diwali, light up Jaipur with exclusive retail offers! Shop now and save up to 50% on festive collections. Limited time offer - visit our store today!",
        "confidence": 0.85,
        "targeting": {"cities": ["jaipur"], "audience": "retail_customers"},
        "budget_allocation": {"digital": 0.6, "print": 0.3, "events": 0.1},
    },
    "mumbai_food_holi": {
        "campaign_id": "camp_mumbai_002",
        "content": "🌈 Celebrate Holi with Mumbai's finest food experiences! Special festive menu with traditional sweets and colorful delicacies. Book your table now!",
        "confidence": 0.78,
        "targeting": {"cities": ["mumbai"], "audience": "food_enthusiasts"},
        "budget_allocation": {"digital": 0.7, "events": 0.2, "print": 0.1},
    },
    "delhi_electronics_dussehra": {
        "campaign_id": "camp_delhi_003",
        "content": "⚡ Dussehra Electronics Sale in Delhi! Up to 40% off on smartphones, laptops, and home appliances. EMI options available. Shop now!",
        "confidence": 0.82,
        "targeting": {"cities": ["delhi"], "audience": "electronics_buyers"},
        "budget_allocation": {"digital": 0.8, "print": 0.15, "events": 0.05},
    },
}


# ============================================================================
# Prediction outputs (captured from TimeGPT + ensemble)
# ============================================================================

DETERMINISTIC_PREDICTION_OUTPUTS = {
    "mumbai_retail_diwali_50k": {
        "predicted_uplift": 45.2,
        "confidence": 0.85,
        "factors": ["diwali_spending", "retail_sector_growth", "mumbai_market"],
        "cached": False,
        "degraded": False,
    },
    "jaipur_food_holi_30k": {
        "predicted_uplift": 32.8,
        "confidence": 0.72,
        "factors": ["holi_festivities", "food_sector", "jaipur_tourism"],
        "cached": False,
        "degraded": False,
    },
    "delhi_electronics_dussehra_100k": {
        "predicted_uplift": 38.5,
        "confidence": 0.80,
        "factors": ["dussehra_sales", "electronics_demand", "delhi_market"],
        "cached": False,
        "degraded": False,
    },
    "low_confidence_scenario": {
        "predicted_uplift": 25.0,
        "confidence": 0.45,  # Below threshold for human review
        "factors": ["insufficient_data"],
        "cached": False,
        "degraded": True,
    },
    "degraded_fallback": {
        "predicted_uplift": 20.0,
        "confidence": 0.50,
        "factors": ["fallback_prediction", "ai_service_unavailable"],
        "cached": True,
        "degraded": True,
    },
}


# ============================================================================
# Embeddings (fixed 1536-dim vectors - simplified for testing)
# ============================================================================

DETERMINISTIC_EMBEDDINGS = {
    "campaign_jaipur_diwali": [0.023] * 1536,
    "campaign_mumbai_holi": [0.017] * 1536,
    "campaign_delhi_dussehra": [0.031] * 1536,
    "query_retail_festival": [0.019] * 1536,
}


# ============================================================================
# Helper functions
# ============================================================================


def get_deterministic_campaign(
    city: str, business: str, festival: str
) -> Dict[str, Any]:
    """Get deterministic AI output for testing."""
    key = f"{city}_{business}_{festival}"
    return DETERMINISTIC_CAMPAIGN_OUTPUTS.get(
        key,
        {
            "campaign_id": f"camp_default_{city}",
            "content": f"Default campaign for {city} {festival}",
            "confidence": 0.5,
            "targeting": {},
            "budget_allocation": {},
        },
    )


def get_deterministic_prediction(
    city: str, business: str, festival: str, budget: int
) -> Dict[str, Any]:
    """Get deterministic prediction for testing."""
    key = f"{city}_{business}_{festival}_{budget//1000}k"
    return DETERMINISTIC_PREDICTION_OUTPUTS.get(
        key,
        {
            "predicted_uplift": 25.0,
            "confidence": 0.60,
            "factors": ["unknown"],
            "cached": False,
            "degraded": True,
        },
    )


def get_low_confidence_prediction() -> Dict[str, Any]:
    """Get a low-confidence prediction for testing DPDP compliance."""
    return DETERMINISTIC_PREDICTION_OUTPUTS["low_confidence_scenario"]


def get_degraded_fallback_prediction() -> Dict[str, Any]:
    """Get a degraded fallback prediction for testing failure scenarios."""
    return DETERMINISTIC_PREDICTION_OUTPUTS["degraded_fallback"]


def get_deterministic_embedding(key: str) -> list:
    """Get deterministic embedding vector for testing."""
    return DETERMINISTIC_EMBEDDINGS.get(key, [0.01] * 1536)
