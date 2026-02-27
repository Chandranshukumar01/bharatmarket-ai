"""LangGraph Agentic Workflow for Campaign Generation
Festival Analyzer → Cultural Adapter → Campaign Generator → Validator.
"""

import logging
import operator
import os
from functools import lru_cache
from typing import Annotated, Any, Dict, TypedDict

import anyio
from langgraph.graph import END, StateGraph

try:
    from langfuse.decorators import observe
except Exception:

    def observe(name=None, as_type=None):
        def decorator(fn):
            return fn

        return decorator


from backend.models.schemas import CampaignDraft
from backend.services.budget_manager import get_budget_manager
from backend.services.prompt_optimizer import get_prompt_optimizer
from backend.services.config_loader import load_cities, load_festivals
from backend.services.graphrag import get_festival_graph_context
from backend.services.graphrag_vector import query_festival_embeddings
from backend.services.rag_chroma import query_similar_campaigns
from backend.services.validation import evaluate_cultural_safety
from config.settings import get_settings

logger = logging.getLogger(__name__)
_CHECKPOINTER = None
_CHECKPOINTER_CTX = None


def get_checkpointer():
    return _CHECKPOINTER


async def setup_checkpointer() -> None:
    global _CHECKPOINTER, _CHECKPOINTER_CTX
    if _CHECKPOINTER is not None:
        return

    settings = get_settings()
    mode = (settings.langgraph_checkpointer or "memory").lower()

    if mode == "memory":
        try:
            from langgraph.checkpoint.memory import InMemorySaver  # type: ignore

            _CHECKPOINTER = InMemorySaver()
        except Exception:
            logger.warning(
                "LangGraph memory checkpointer unavailable; running without checkpointing."
            )
        return

    if mode == "postgres":
        if not settings.langgraph_postgres_url:
            logger.warning(
                "LANGGRAPH_POSTGRES_URL not set; skipping Postgres checkpointer."
            )
            return
        try:
            from langgraph.checkpoint.postgres import PostgresSaver  # type: ignore
        except Exception:
            logger.warning(
                "LangGraph PostgresSaver unavailable; install extras to enable checkpointing."
            )
            return
        try:
            ctx = PostgresSaver.from_conn_string(settings.langgraph_postgres_url)
            checkpointer = ctx.__enter__()
            await anyio.to_thread.run_sync(checkpointer.setup)
            _CHECKPOINTER = checkpointer
            _CHECKPOINTER_CTX = ctx
        except Exception:
            logger.warning("Failed to initialize LangGraph Postgres checkpointer.")


def close_checkpointer() -> None:
    global _CHECKPOINTER, _CHECKPOINTER_CTX
    if _CHECKPOINTER_CTX is not None:
        try:
            _CHECKPOINTER_CTX.__exit__(None, None, None)
        except Exception as e:
            logger.warning(f"Failed to close checkpointer context: {e}")
    _CHECKPOINTER = None
    _CHECKPOINTER_CTX = None


# Define state schema
class CampaignState(TypedDict):
    """State for campaign generation workflow."""

    city: str
    festival: str
    business_type: str
    budget: float
    language: str
    tone: str

    # Intermediate states
    festival_data: Dict[str, Any]
    cultural_context: Dict[str, Any]
    campaign_draft: Dict[str, Any]
    validation_result: Dict[str, Any]
    final_campaign: Dict[str, Any]
    is_demo_mode: bool  # True when mock fallback is used

    graph_context: Dict[str, Any]
    similar_campaigns: list

    # Metadata
    iteration_count: Annotated[int, operator.add]


# Agent 1: Festival Analyzer
@observe(name="festival_analyzer_agent")
def festival_analyzer(state: CampaignState) -> CampaignState:
    """Query festival sales patterns from YAML and optional GraphRAG + Vector DB."""
    logger.info(f"🔍 Analyzing festival: {state['festival']} in {state['city']}")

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
        # Fallback ROI multipliers by festival (based on historical commercial impact)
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
            {
                "name": match.get("name"),
                "score": match.get("score"),
            }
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


# Agent 2: Cultural Adapter
@observe(name="cultural_adapter_agent")
def cultural_adapter(state: CampaignState) -> CampaignState:
    """Retrieve cultural nuances from CNL (Cultural Nuance Lexicon)
    using YAML configuration.
    """
    logger.info(f"🌍 Adapting for culture: {state['city']} - {state['language']}")

    cities = load_cities()
    city_key = (state.get("city") or "").lower()
    city_obj = cities.get(city_key, {}) if isinstance(cities, dict) else {}

    cultural = city_obj.get("cultural_context") if isinstance(city_obj, dict) else {}
    if not isinstance(cultural, dict):
        cultural = {}

    comms = cultural.get("communication_style", {})
    if not isinstance(comms, dict):
        comms = {}

    pricing = cultural.get("pricing_psychology", {})
    if not isinstance(pricing, dict):
        pricing = {}

    colors = cultural.get("color_preferences", {})
    if not isinstance(colors, dict):
        colors = {}

    state["cultural_context"] = {
        "tone": comms.get("tone", ""),
        "formality": comms.get("formality", ""),
        "key_phrases": comms.get("key_phrases", []),
        "avoid": comms.get("avoid", []),
        "pricing_preferred_endings": pricing.get("preferred_endings", []),
        "pricing_avoid": pricing.get("avoid", []),
        "color_auspicious": colors.get("auspicious", []),
        "color_avoid": colors.get("avoid", []),
        "timing_preferences": cultural.get("timing_preferences", {}),
    }

    return state


# Helper function at module level
def _generate_with_llm(llm, state, prompt_optimizer=None, variant_name=None):
    try:
        festival_data = state.get("festival_data") or {}
        cultural_context = state.get("cultural_context") or {}

        # Use prompt optimizer if available
        if prompt_optimizer is None:
            prompt_optimizer = get_prompt_optimizer()

        # Get variant for this campaign
        variant = prompt_optimizer.get_variant_for_test(
            "campaign_generation",
            state.get("business_type", "unknown"),
            force_variant=variant_name,
        )

        # Store which variant was used
        state["prompt_variant_used"] = variant.name

        # Build rich context for prompt
        city = state.get("city", "")
        festival = state.get("festival", "")
        business_type = state.get("business_type", "")

        # Determine city tier
        tier1_cities = {
            "mumbai",
            "delhi",
            "bangalore",
            "hyderabad",
            "chennai",
            "kolkata",
            "pune",
        }
        tier2_cities = {
            "ahmedabad",
            "jaipur",
            "lucknow",
            "kanpur",
            "nagpur",
            "indore",
            "thane",
        }
        city_lower = city.lower()
        if city_lower in tier1_cities:
            city_tier = "1"
        elif city_lower in tier2_cities:
            city_tier = "2"
        else:
            city_tier = "3"

        # Festival importance (simplified - would come from festival database)
        festival_importance = {
            "diwali": 10,
            "dhanteras": 9,
            "navratri": 8,
            "eid_ul_fitr": 9,
            "holi": 7,
            "christmas": 6,
            "ganesh_chaturthi": 7,
            "karwa_chauth": 6,
        }.get(festival.lower().replace("_", " ").split()[0], 5)

        # Cultural context
        festival_psychology = {
            "diwali": "Auspicious purchases, gift-giving, home renovation, prosperity",
            "holi": "Joy, social gathering, color, playfulness, spring celebration",
            "eid_ul_fitr": "Gratitude, family feasts, new clothes, charity, blessings",
            "dhanteras": "Gold/jewelry buying, investment, auspicious timing",
        }.get(
            festival.lower().replace("_", " ").split()[0],
            "Traditional celebration with family",
        )

        purchase_drivers = (
            "Quality, trust, festival auspiciousness, social proof, value for money"
        )
        price_sensitivity = (
            "Medium-High - look for deals but prioritize trust and quality"
        )

        # Render optimized prompt
        prompt = variant.render(
            city=city,
            festival=festival,
            business_type=business_type,
            budget=state.get("budget", 0),
            language=state.get("language", "hindi"),
            tone=state.get("tone", "balanced"),
            festival_uplift=festival_data.get("avg_uplift_percent", 25),
            cultural_tone=cultural_context.get("tone", "neutral"),
            # Enhanced context
            city_tier=city_tier,
            festival_importance=festival_importance,
            festival_psychology=festival_psychology,
            purchase_drivers=purchase_drivers,
            price_sensitivity=price_sensitivity,
            # Competitive context (simplified)
            unique_value_prop=f"Tailored {festival} campaigns for {business_type} in {city}",
            festival_expectations=f"Special {festival} offers and festive atmosphere",
        )

        logger.info(f"📝 Using prompt variant: {variant.name} (v{variant.version})")

        structured_llm = llm.with_structured_output(CampaignDraft, method="json_schema")
        response = structured_llm.invoke(prompt)
        return response
    except Exception as e:
        logger.error(f"LLM generation failed: {e}")
        return None


# Agent 3: Campaign Generator
@observe(name="campaign_generator_agent")
def campaign_generator(state: CampaignState) -> CampaignState:
    """Generate campaign using Gemini (optional) with structured output."""
    logger.info(f"✨ Generating campaign for {state['business_type']}")

    campaign_draft = None
    settings = get_settings()
    budget_mgr = get_budget_manager()

    # 0. Check Free Tier Budget or Explicit Demo Mode
    if os.getenv("DEMO_MODE") == "true" or not budget_mgr.check_and_increment(
        "gemini_api"
    ):
        logger.warning(
            "🚨 Demo Mode active or Free tier budget reached. Forcing Mock Gen."
        )
        state["is_demo_mode"] = True
        campaign_draft = None
    else:
        # 1. Try Primary Model (Gemini)
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            primary_llm = ChatGoogleGenerativeAI(
                model=settings.google_model,
                google_api_key=settings.google_api_key,
                temperature=0.7,
            )
            logger.info("🤖 Using Primary Model: Gemini")
            campaign_draft = _generate_with_llm(primary_llm, state)
            if campaign_draft:
                state["is_demo_mode"] = False  # Real AI response
        except Exception as e:
            logger.warning(f"⚠️ Primary Model Failed: {e}")
            campaign_draft = None

    # 2. Fallback Model (GPT-4o / OpenAI)
    if not campaign_draft:
        try:
            logger.info("🔄 Switching to Fallback Model: GPT-4o-mini")
            from langchain_openai import ChatOpenAI

            fallback_llm = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=os.getenv("OPENAI_API_KEY"),
                temperature=0.7,
            )
            campaign_draft = _generate_with_llm(fallback_llm, state)
            if campaign_draft:
                state["is_demo_mode"] = False  # Real AI response
        except Exception as e:
            logger.error(f"❌ Fallback Model Failed: {e}")
            campaign_draft = None

    # 3. Emergency Demo Mock (Rate Limit / API Outage Protection)
    if campaign_draft is None:
        logger.warning(
            "⚠️ All Models Failed (Likely Rate Limit). Engaging Demo Mock Mode."
        )
        state["is_demo_mode"] = True  # Mark as demo mode for UI indicator
        city = state["city"].title()
        festival = state["festival"].replace("_", " ").title()
        lang = state["language"].lower()
        biz = state["business_type"]

        # Multilingual Context-aware mock content
        if lang == "hindi":
            campaign_draft = CampaignDraft(
                whatsapp_text=(
                    f"🪔 {festival} महाधमाका! {biz} पर 20% छूट\n"
                    f"✨ मेकिंग चार्ज 100% माफ\n"
                    f"📍 {city} स्पेशल\n"
                    f"⏰ सीमित समय के लिए\n"
                    f"👉 अभी बुक करें: wa.me/919XXXXXXX"
                ),
                sms_text=(f"{festival} स्पेशल! {city} में {biz} पर भारी छूट. आज ही आएं."),
                offer=f"{festival} महाधमाका 20% छूट",
                cta="अभी ऑर्डर करें",
                disclaimer="शर्तें लागू।",
            )
        elif lang == "tamil":
            campaign_draft = CampaignDraft(
                whatsapp_text=(
                    f"🪔 {festival} மெகா விற்பனை! {biz}ல் 20% தள்ளுபடி\n"
                    f"✨ மேக்கிங் கட்டணம் இல்லை\n"
                    f"📍 {city} சிறப்பு\n"
                    f"⏰ குறைந்த நேரம் மட்டும்\n"
                    f"👉 இப்போதே பதிவு செய்யுங்கள்: wa.me/919XXXXXXX"
                ),
                sms_text=(
                    f"{festival} சிறப்பு! {city}ல் {biz}ல் 20% தள்ளுபடி. இன்றே வாருங்கள்."
                ),
                offer=f"{festival} சிறப்பு 20% தள்ளுபடி",
                cta="இப்போது முன்பதிவு செய்",
                disclaimer="விதிமுறைகள் பொருந்தும்.",
            )
        elif lang == "gujarati":
            campaign_draft = CampaignDraft(
                whatsapp_text=(
                    f"🪔 {festival} મેગા સેલ! {biz} પર 20% ડિસ્કાઉન્ટ\n"
                    f"✨ મેકિંગ ચાર્જ ઝીરો\n"
                    f"📍 {city} એક્સક્લુઝિવ\n"
                    f"⏰ મર્યાદિત સમય\n"
                    f"👉 હવે બુક કરો: wa.me/919XXXXXXX"
                ),
                sms_text=(f"{festival} સ્પેશિયલ! {city}માં {biz} પર 20% છૂટ. આજે મળો."),
                offer=f"{festival} સ્પેશિયલ 20% ડિસ્કાઉન્ટ",
                cta="અત્યારે બુક કરો",
                disclaimer="T&C લાગુ.",
            )
        elif lang == "marathi":
            campaign_draft = CampaignDraft(
                whatsapp_text=(
                    f"🪔 {festival} मेगा सेल! {biz}वर 20% सूट\n"
                    f"✨ मेकिंग चार्जेस नाहीत\n"
                    f"📍 {city} स्पेशल\n"
                    f"⏰ मर्यादित वेळासाठी\n"
                    f"👉 आत्ताच बुक करा: wa.me/919XXXXXXX"
                ),
                sms_text=(f"{festival} स्पेशल! {city}मध्ये {biz}वर 20% सूट. आजच भेट द्या."),
                offer=f"{festival} स्पेशल 20% सूट",
                cta="आत्ता बुक करा",
                disclaimer="अटी लागू.",
            )
        else:  # Default English
            campaign_draft = CampaignDraft(
                whatsapp_text=(
                    f"🪔 {festival} Mega Sale! 20% off on {biz}.\n"
                    f"✨ Zero Making Charges\n"
                    f"📍 Exclusive for {city}\n"
                    f"⏰ Limited Time Offer\n"
                    f"👉 Book Now: wa.me/919XXXXXXX"
                ),
                sms_text=(
                    f"{festival} Special in {city}! "
                    f"Flat 20% off on {biz}. Visit us today."
                ),
                offer=f"{festival} Special 20% Off",
                cta="Book Now",
                disclaimer="T&C Apply.",
            )

    state["campaign_draft"] = campaign_draft.model_dump()

    if "iteration_count" not in state:
        state["iteration_count"] = 0
    state["iteration_count"] += 1

    return state


# Agent 4: Cultural Validator
@observe(name="cultural_validator_agent")
def cultural_validator(state: CampaignState) -> CampaignState:
    """Validate cultural appropriateness.

    3-Tier Validation:
    1. Technical (no hallucinations, formatting correct)
    2. Cultural (native speaker check, tone appropriate)
    3. Compliance (DPDP Act, advertising standards)

    """
    logger.info(f"✅ Validating campaign (iteration {state.get('iteration_count', 1)})")

    campaign_draft = state.get("campaign_draft") or {}
    if not isinstance(campaign_draft, dict):
        campaign_draft = {}

    validation = evaluate_cultural_safety(
        text=campaign_draft.get("whatsapp_text", ""),
        cultural_context=state.get("cultural_context") or {},
        cta=campaign_draft.get("cta"),
        offer=campaign_draft.get("offer"),
    )
    state["validation_result"] = validation

    return state


# Conditional routing
def should_regenerate(state: CampaignState) -> str:
    """Decide whether to regenerate campaign or finalize.

    Prevents infinite regeneration loops by checking max iterations before score threshold.
    """
    if state.get("iteration_count", 1) >= 3:
        logger.info("⏰ Max iterations reached, finalizing...")
        return "finalizer"

    if state["validation_result"]["score"] < 0.85:
        logger.warning("⚠️ Validation failed, regenerating...")
        return "campaign_generator"

    return "finalizer"


# Finalizer
def finalizer(state: CampaignState) -> CampaignState:
    """Package final output."""
    logger.info("📦 Finalizing campaign...")

    campaign_draft = state.get("campaign_draft") or {}
    if not isinstance(campaign_draft, dict):
        campaign_draft = {}

    state["final_campaign"] = {
        "message": campaign_draft.get("whatsapp_text", ""),
        "draft": campaign_draft,
        "cultural_score": state["validation_result"]["score"],
        "validation": state["validation_result"],
        "expected_roi": state["festival_data"]["historical_roi"],
        "budget_allocation": {
            "whatsapp": state["budget"] * 0.4,
            "sms": state["budget"] * 0.3,
            "local_newspaper": state["budget"] * 0.2,
            "contingency": state["budget"] * 0.1,
        },
        "timeline": {
            "phase_1": "Awareness (7 days before)",
            "phase_2": "Offer (3 days before)",
            "phase_3": "Urgency (day of festival)",
        },
        "is_demo_mode": state.get("is_demo_mode", False),  # UI indicator
    }

    return state


# Build LangGraph workflow
@lru_cache(maxsize=1)
def build_campaign_workflow():
    """Build and compile the LangGraph workflow.

    Returns:
        CompiledGraph: Ready-to-use workflow

    """
    workflow = StateGraph(CampaignState)

    # Add nodes
    workflow.add_node("festival_analyzer", festival_analyzer)
    workflow.add_node("cultural_adapter", cultural_adapter)
    workflow.add_node("campaign_generator", campaign_generator)
    workflow.add_node("cultural_validator", cultural_validator)
    workflow.add_node("finalizer", finalizer)

    # Add edges
    workflow.set_entry_point("festival_analyzer")
    workflow.add_edge("festival_analyzer", "cultural_adapter")
    workflow.add_edge("cultural_adapter", "campaign_generator")
    workflow.add_edge("campaign_generator", "cultural_validator")

    # Conditional edge (retry loop)
    workflow.add_conditional_edges(
        "cultural_validator",
        should_regenerate,
        {"campaign_generator": "campaign_generator", "finalizer": "finalizer"},
    )

    workflow.add_edge("finalizer", END)

    # Compile
    checkpointer = get_checkpointer()
    if checkpointer:
        app = workflow.compile(checkpointer=checkpointer)
    else:
        app = workflow.compile()

    return app


# Main execution function
async def generate_campaign_with_langgraph(
    city: str,
    festival: str,
    business_type: str,
    budget: float,
    language: str = "hindi",
    tone: str = "balanced",
):
    """Execute the full campaign generation workflow.

    Args:
        city: Target city (jaipur, lucknow, surat)
        festival: Festival ID (e.g., dhanteras_2024)
        business_type: Business type (jewelry, textiles, electronics)
        budget: Campaign budget in INR
        language: Target language (hindi, gujarati, tamil)

    Returns:
        dict: Final campaign with all metadata

    """
    logger.info("\n" + "=" * 60)
    logger.info("🚀 Starting LangGraph Campaign Generation Workflow")
    logger.info("=" * 60 + "\n")

    # Build workflow
    app = build_campaign_workflow()

    # Initial state
    initial_state = {
        "city": city,
        "festival": festival,
        "business_type": business_type,
        "budget": budget,
        "language": language,
        "tone": tone,
        "iteration_count": 0,
    }

    # Execute workflow with thread_id for checkpointer
    import uuid

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = await anyio.to_thread.run_sync(
        lambda: app.invoke(initial_state, config=config)
    )

    logger.info("\n" + "=" * 60)
    logger.info("✅ Campaign Generation Complete!")
    logger.info("=" * 60 + "\n")

    final = result["final_campaign"]

    # Only attempt Langfuse flush if observability is enabled and configured
    settings = get_settings()
    if settings.enable_observability and settings.langfuse_public_key:
        try:
            from langfuse import get_client  # type: ignore

            client = get_client()
            if client:
                client.flush()
        except ImportError:
            pass  # Langfuse not installed - silently skip
        except Exception as e:
            logger.warning(f"Failed to flush Langfuse client: {e}")

    return final


# Test function
if __name__ == "__main__":
    import asyncio

    # Test the workflow
    result = asyncio.run(
        generate_campaign_with_langgraph(
            city="jaipur",
            festival="dhanteras_2024",
            business_type="jewelry",
            budget=25000,
            language="hindi",
        )
    )

    print("\n📊 Final Campaign:")
    print(result)
