import logging
from ..state import CampaignState
from backend.core.config.loader import load_festivals
from backend.domain.ai.graphrag import get_festival_graph_context
from backend.domain.ai.graphrag_vector import query_festival_embeddings
from backend.domain.ai.rag_chroma import query_similar_campaigns

logger = logging.getLogger(__name__)


def festival_analyzer(state: CampaignState) -> CampaignState:
    """Query festival sales patterns from YAML and optional GraphRAG + Vector DB."""
    logger.info(f"Analyzing festival: {state['festival']} in {state['city']}")

    festivals = load_festivals()
    festival_key = (state.get("festival") or "").lower()
    city_key = (state.get("city") or "").lower()
    business_type = (state.get("business_type") or "").lower()

    festival_obj = (
        festivals.get(festival_key, {}) if isinstance(festivals, dict) else {}
    )
    regional = (
        (festival_obj.get("regional_variations") or {}).get(city_key, {})
        if isinstance(festival_obj, dict)
        else {}
    )
    business_insights = (
        (festival_obj.get("business_insights") or {}).get(business_type, {})
        if isinstance(festival_obj, dict)
        else {}
    )

    avg_uplift = regional.get("avg_sales_uplift_percent")
    if avg_uplift is None:
        avg_uplift = 0

    peak_window = regional.get("peak_shopping_window")
    if not isinstance(peak_window, list):
        peak_window = []

    top_products = business_insights.get("key_products")
    if not isinstance(top_products, list):
        top_products = regional.get("top_categories")
    if not isinstance(top_products, list):
        top_products = []

    demand_multiplier = business_insights.get("demand_multiplier")
    if demand_multiplier is None:
        # Fallback ROI multipliers by festival
        FESTIVAL_ROI_DEFAULTS = {
            "diwali": 4.5,
            "dhanteras": 4.2,
            "navratri": 3.5,
            "eid_ul_fitr": 3.0,
            "eid_al_adha": 2.8,
            "christmas": 2.5,
            "ganesh_chaturthi": 2.3,
            "karwa_chauth": 2.2,
            "teej": 2.0,
            "raksha_bandhan": 1.9,
            "janmashtami": 1.8,
            "holi": 1.8,
            "onam": 1.7,
            "baisakhi": 1.6,
            "uttarayan": 1.5,
        }
        demand_multiplier = FESTIVAL_ROI_DEFAULTS.get(festival_key, 1.5)

    historical_roi = float(round(min(5.0, max(0.5, demand_multiplier / 2.0)), 2))

    graph_context = get_festival_graph_context(
        city=city_key,
        festival=festival_key,
        business_type=business_type,
    )
    vector_matches = query_festival_embeddings(
        query_text=f"{festival_key} {city_key} {business_type} festival",
        top_k=3,
    )
    if vector_matches:
        graph_context = graph_context or {}
        graph_context["vector_matches"] = [
            {"name": match.get("name"), "score": match.get("score")}
            for match in vector_matches
        ]

    if isinstance(graph_context, dict):
        graph_avg = graph_context.get("avg_uplift_percent")
        if avg_uplift in (0, None) and isinstance(graph_avg, (int, float)):
            avg_uplift = graph_avg
        graph_products = graph_context.get("key_products")
        if not top_products and isinstance(graph_products, list):
            top_products = graph_products
        graph_multiplier = graph_context.get("demand_multiplier")
        if isinstance(graph_multiplier, (int, float)) and demand_multiplier == 1.0:
            demand_multiplier = graph_multiplier

    similar_campaigns = query_similar_campaigns(
        query_text=f"{city_key} {festival_key} {business_type} festival campaign",
        filters={
            "city": city_key,
            "festival": festival_key,
            "business_type": business_type,
        },
    )

    state["festival_data"] = {
        "festival_key": festival_key,
        "avg_uplift_percent": avg_uplift,
        "peak_window": peak_window,
        "top_products": top_products,
        "demand_multiplier": demand_multiplier,
        "historical_roi": historical_roi,
    }

    state["graph_context"] = graph_context or {}
    state["similar_campaigns"] = similar_campaigns or []

    return state
