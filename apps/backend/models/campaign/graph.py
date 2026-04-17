import logging
import uuid
from langgraph.graph import END, StateGraph
from .state import CampaignState
from .nodes.analyzer import festival_analyzer
from .nodes.adapter import cultural_adapter
from .nodes.generator import campaign_generator
from .nodes.validator import cultural_validator, should_regenerate
from .nodes.finalizer import finalizer
from backend.domain.common.checkpointer import get_checkpointer_from_settings
from backend.di import get_container

logger = logging.getLogger(__name__)


def _create_campaign_workflow():
    """Factory for assembling modular nodes into a StateGraph."""
    workflow = StateGraph(CampaignState)

    workflow.add_node("festival_analyzer", festival_analyzer)
    workflow.add_node("cultural_adapter", cultural_adapter)
    workflow.add_node("campaign_generator", campaign_generator)
    workflow.add_node("cultural_validator", cultural_validator)
    workflow.add_node("finalizer", finalizer)

    workflow.set_entry_point("festival_analyzer")
    workflow.add_edge("festival_analyzer", "cultural_adapter")
    workflow.add_edge("cultural_adapter", "campaign_generator")
    workflow.add_edge("campaign_generator", "cultural_validator")

    workflow.add_conditional_edges(
        "cultural_validator",
        should_regenerate,
        {"campaign_generator": "campaign_generator", "finalizer": "finalizer"},
    )

    workflow.add_edge("finalizer", END)

    checkpointer = get_checkpointer_from_settings()
    if checkpointer and checkpointer.is_available():
        return workflow.compile(checkpointer=checkpointer.get_saver())
    return workflow.compile()


def build_campaign_workflow():
    """Assemble modular nodes into a StateGraph via ServiceContainer.

    2026 Migration: Replaced @lru_cache with container-managed singleton.
    Benefits:
    - Proper lifecycle with cleanup
    - Test isolation via container.reset()
    - No @lru_cache state leaks
    """
    container = get_container()
    if "campaign_workflow" not in container._app_scope:
        container.register(
            "campaign_workflow", factory=_create_campaign_workflow, singleton=True
        )
    return container.get("campaign_workflow", scope="app")


async def generate_campaign_with_langgraph(
    city: str,
    festival: str,
    business_type: str,
    budget: float,
    language: str = "hindi",
    tone: str = "balanced",
):
    """Entry point for the modular campaign generation workflow."""
    logger.info("Executing Modular LangGraph Workflow")

    app = build_campaign_workflow()

    initial_state = {
        "city": city,
        "festival": festival,
        "business_type": business_type,
        "budget": budget,
        "language": language,
        "tone": tone,
        "iteration_count": 0,
    }

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = await app.ainvoke(initial_state, config=config)

    return result.get("final_campaign")
