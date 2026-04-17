from typing import Any, Dict, Optional

import structlog
from prometheus_client import Counter, REGISTRY

from backend.core.clients import get_neo4j_driver
from backend.core.config.settings import BUSINESS_CONFIG, CITY_CONFIG

logger = structlog.get_logger(__name__)


# Custom Prometheus Metrics (idempotent - safe for module re-import in tests)
def _get_or_create_counter(name, description, labels):
    _c = REGISTRY._names_to_collectors
    return _c.get(name + "_total") or _c.get(name) or Counter(name, description, labels)


GRAPHRAG_QUERIES = _get_or_create_counter(
    "graphrag_queries_total",
    "Total GraphRAG queries by source",
    ["source"],
)


def _fetch_from_neo4j(
    driver, city: str, festival: str, business_type: str
) -> Optional[Dict[str, Any]]:
    """Execute Cypher query to get real graph context."""
    query = """
    MATCH (c:City {name: $city})
    MATCH (f:Festival {id: $festival})
    MATCH (b:Business {type: $business_type})

    // Find relationships
    OPTIONAL MATCH (c)-[r1:HOSTS]->(f)
    OPTIONAL MATCH (f)-[r2:IMPACTS]->(b)

    RETURN
        c.name as city,
        f.name as festival,
        f.commercial_impact_score as impact,
        b.festival_sensitivity as sensitivity,
        r2.uplift_factor as uplift,
        r2.messaging_angle as angle
    """
    try:
        with driver.session() as session:
            result = session.run(
                query, city=city, festival=festival, business_type=business_type
            ).single()
            if result:
                return {
                    "city": result["city"],
                    "festival": result["festival"],
                    "avg_uplift_percent": float(result["uplift"] or 15.0),
                    "demand_multiplier": 1.0 + (float(result["impact"] or 3) / 10.0),
                    "key_products": [],  # Would need another query or richer graph
                    "peak_window": "2 weeks before festival",
                    "messaging_angle": result["angle"] or "Celebrate effectively",
                    "summary": f"Graph-derived insight: {result['angle']}",
                    "is_simulated": False,
                }
    except Exception as e:
        logger.warning("Neo4j query failed", error=str(e))
        return None
    return None


def get_festival_graph_context(
    *, city: str, festival: str, business_type: str
) -> Dict[str, Any]:
    """Fetch GraphRAG context. Tries Neo4j first, falls back to simulation."""
    # 1. Try Neo4j
    driver = get_neo4j_driver()
    if driver:
        try:
            real_data = _fetch_from_neo4j(driver, city, festival, business_type)
            if real_data:
                logger.info("Served context from Neo4j Graph")
                GRAPHRAG_QUERIES.labels(source="neo4j").inc()
                return real_data
        except Exception as e:
            logger.warning("Failed to connect to Neo4j", error=str(e))

    # 2. Fallback to Simulation (Static Config)
    logger.info("Serving simulated graph context (Fallback)")
    GRAPHRAG_QUERIES.labels(source="simulation").inc()

    city_key = city.lower()
    festival_key = festival.lower()
    business_key = business_type.lower()

    city_data = CITY_CONFIG.get(city_key)
    biz_data = BUSINESS_CONFIG.get(business_key)

    if not city_data or not biz_data:
        return {"is_simulated": True, "error": "Configuration not found"}

    # Calculate Uplift & Multiplier based on heuristic rules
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

    # Derive Messaging Angle
    emotions = biz_data.get("key_emotions", [])
    tone = city_data.get("cultural_notes", {}).get("communication_style", "respectful")
    messaging_angle = f"Focus on {', '.join(emotions[:2])} using a {tone} tone."

    # Create Summary
    avg_uplift = round(base_uplift, 1)
    demand_multiplier = round(demand_multiplier, 1)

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
        "is_simulated": True,  # Flag for UI Demo Badge
    }
