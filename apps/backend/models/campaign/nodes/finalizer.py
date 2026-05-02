import logging
from ..state import CampaignState

logger = logging.getLogger(__name__)


def finalizer(state: CampaignState) -> CampaignState:
    """Package final output."""
    logger.info("📦 Finalizing campaign...")

    campaign_draft = state.get("campaign_draft") or {}
    validation_result = state.get("validation_result") or {"score": 0}

    state["final_campaign"] = {
        "message": campaign_draft.get("whatsapp_text", ""),
        "draft": campaign_draft,
        "cultural_score": validation_result.get("score", 0),
        "validation": validation_result,
        "expected_roi": (state.get("festival_data") or {}).get("historical_roi", 0),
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
        "is_demo_mode": state.get("is_demo_mode", False),
    }

    return state
