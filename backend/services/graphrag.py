from typing import Dict, Any, List, Optional
from config.settings import CITY_CONFIG, BUSINESS_CONFIG, get_settings


def get_festival_graph_context(*, city: str, festival: str, business_type: str) -> Dict[str, Any]:
    """Fetch GraphRAG context from static configuration (Simulated Knowledge Graph).
    
    Replaces Neo4j dependency with zero-cost Python dictionaries for portfolio demo.
    """
    city_key = city.lower()
    festival_key = festival.lower()
    business_key = business_type.lower()
    
    city_data = CITY_CONFIG.get(city_key)
    biz_data = BUSINESS_CONFIG.get(business_key)
    
    if not city_data or not biz_data:
        return {}

    # 1. Calculate Uplift & Multiplier based on heuristic rules
    base_uplift = 15.0
    demand_multiplier = 1.2
    
    # City-Festival Match
    city_festivals = [f.lower() for f in city_data.get("key_festivals", [])]
    if festival_key in city_festivals:
        base_uplift += 10.0
        demand_multiplier += 0.3
    
    # Business-Festival Match (Stronger signal)
    peak_festivals = [f.lower() for f in biz_data.get("peak_festivals", [])]
    if festival_key in peak_festivals:
        base_uplift += 20.0
        demand_multiplier += 1.0
        
    # Sensitivity Multiplier
    sensitivity = biz_data.get("festival_sensitivity", "medium")
    if sensitivity == "very_high":
        demand_multiplier *= 1.5
    elif sensitivity == "high":
        demand_multiplier *= 1.2
        
    # 2. Derive Messaging Angle
    emotions = biz_data.get("key_emotions", [])
    tone = city_data.get("cultural_notes", {}).get("communication_style", "respectful")
    messaging_angle = f"Focus on {', '.join(emotions[:2])} using a {tone} tone."

    # 3. Create Summary
    avg_uplift = round(base_uplift, 1)
    demand_multiplier = round(demand_multiplier, 1)
    
    # Explicitly type key_products as List[str] to match original signature
    key_products: list[str] = city_data.get("key_sectors", [])
    
    summary = (
        f"Avg uplift: {avg_uplift}%. "
        f"Demand multiplier: {demand_multiplier}x. "
        f"Top products: {', '.join(key_products[:3])}."
    )

    return {
        "city": city,
        "festival": festival,
        "avg_uplift_percent": avg_uplift,
        "demand_multiplier": demand_multiplier,
        "key_products": key_products,
        "peak_window": "2 weeks before festival",  # Static heuristic
        "messaging_angle": messaging_angle,
        "summary": summary,
    }
