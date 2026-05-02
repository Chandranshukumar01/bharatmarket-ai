import asyncio
import logging
import os
from ..state import CampaignState
from backend.models.schemas import CampaignDraft
from backend.domain.analytics.budget_manager import get_budget_manager
from backend.domain.ai.prompt_optimizer import get_prompt_optimizer
from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


async def _generate_with_llm(llm, state, prompt_optimizer=None, variant_name=None):
    """Generate campaign content using LLM with explicit safety timeouts."""
    timeout_seconds = 30
    try:
        # Use asyncio.timeout (Python 3.11+) instead of anyio.fail_after
        async with asyncio.timeout(timeout_seconds):
            festival_data = state.get("festival_data") or {}
            cultural_context = state.get("cultural_context") or {}

            if prompt_optimizer is None:
                prompt_optimizer = get_prompt_optimizer()

            variant = prompt_optimizer.get_variant_for_test(
                "campaign_generation",
                state.get("business_type", "unknown"),
                force_variant=variant_name,
            )

            state["prompt_variant_used"] = variant.name

            # Build rich context for prompt
            city = state.get("city", "")
            festival = state.get("festival", "")
            business_type = state.get("business_type", "")

            # Simplified tier/importance logic (could be moved to a helper)
            city_tier = (
                "1"
                if city.lower()
                in {
                    "mumbai",
                    "delhi",
                    "bangalore",
                    "hyderabad",
                    "chennai",
                    "kolkata",
                    "pune",
                }
                else "2"
            )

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

            prompt = variant.render(
                city=city,
                festival=festival,
                business_type=business_type,
                budget=state.get("budget", 0),
                language=state.get("language", "hindi"),
                tone=state.get("tone", "balanced"),
                festival_uplift=festival_data.get("avg_uplift_percent", 25),
                cultural_tone=cultural_context.get("tone", "neutral"),
                city_tier=city_tier,
                festival_importance=festival_importance,
                festival_psychology="Traditional celebration with family",
                purchase_drivers="Quality, trust, festival auspiciousness",
                price_sensitivity="Medium-High",
                unique_value_prop=f"Tailored {festival} campaigns for {business_type} in {city}",
                festival_expectations=f"Special {festival} offers",
            )

            structured_llm = llm.with_structured_output(
                CampaignDraft, method="json_schema"
            )
            return await structured_llm.ainvoke(prompt)
    except Exception as e:
        logger.error(f"LLM generation failed: {e}")
        return None


async def campaign_generator(state: CampaignState) -> CampaignState:
    """Generate campaign using Gemini or Fallback with structured output."""
    logger.info(f"Generating campaign for {state['business_type']}")

    campaign_draft = None
    settings = get_settings()
    budget_mgr = get_budget_manager()

    if os.getenv("DEMO_MODE") == "true" or not budget_mgr.check_and_increment(
        "gemini_api"
    ):
        logger.warning(
            "Demo Mode active or Free tier budget reached. Forcing Mock Gen."
        )
        state["is_demo_mode"] = True
    else:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            primary_llm = ChatGoogleGenerativeAI(
                model=settings.google_model,
                google_api_key=settings.google_api_key,
                temperature=0.7,
            )
            campaign_draft = await _generate_with_llm(primary_llm, state)
            if campaign_draft:
                state["is_demo_mode"] = False
        except Exception as e:
            logger.warning(f"Primary Model Failed: {e}")

    if not campaign_draft and not state.get("is_demo_mode"):
        try:
            from langchain_openai import ChatOpenAI

            fallback_llm = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=os.getenv("OPENAI_API_KEY"),
                temperature=0.7,
            )
            campaign_draft = await _generate_with_llm(fallback_llm, state)
            if campaign_draft:
                state["is_demo_mode"] = False
        except Exception as e:
            logger.error(f"Fallback Model Failed: {e}")

    if not campaign_draft:
        # Emergency Demo Mock
        state["is_demo_mode"] = True
        city = state["city"].title()
        festival = state["festival"].replace("_", " ").title()
        biz = state["business_type"]
        campaign_draft = CampaignDraft(
            whatsapp_text=f"🪔 {festival} Mega Sale at {biz} in {city}! Book Now.",
            sms_text=f"{festival} Special at {biz} in {city}!",
            offer=f"{festival} Special Offer",
            cta="Book Now",
            disclaimer="T&C Apply.",
        )

    state["campaign_draft"] = (
        campaign_draft.model_dump()
        if hasattr(campaign_draft, "model_dump")
        else campaign_draft
    )
    state["iteration_count"] = state.get("iteration_count", 0) + 1
    return state
