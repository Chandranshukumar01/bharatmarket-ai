import logging
from ..state import CampaignState
from backend.core.security.validation import evaluate_cultural_safety

logger = logging.getLogger(__name__)


def cultural_validator(state: CampaignState) -> CampaignState:
    """Validate cultural appropriateness."""
    logger.info(f"✅ Validating campaign (iteration {state.get('iteration_count', 1)})")

    campaign_draft = state.get("campaign_draft") or {}
    validation = evaluate_cultural_safety(
        text=campaign_draft.get("whatsapp_text", ""),
        cultural_context=state.get("cultural_context") or {},
        cta=campaign_draft.get("cta"),
        offer=campaign_draft.get("offer"),
    )
    state["validation_result"] = validation
    return state


def should_regenerate(state: CampaignState) -> str:
    """Decide whether to regenerate campaign or finalize."""
    if state.get("iteration_count", 1) >= 3:
        logger.info("⏰ Max iterations reached, finalizing...")
        return "finalizer"

    validation_result = state.get("validation_result")
    if validation_result and validation_result.get("score", 0) < 0.85:
        logger.warning("⚠️ Validation failed, regenerating...")
        return "campaign_generator"

    return "finalizer"
