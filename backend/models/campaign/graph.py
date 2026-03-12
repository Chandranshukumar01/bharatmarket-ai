import logging
import uuid
from functools import lru_cache
from langgraph.graph import END, StateGraph
from .state import CampaignState
from .nodes.analyzer import festival_analyzer
from .nodes.adapter import cultural_adapter
from .nodes.generator import campaign_generator
from .nodes.validator import cultural_validator, should_regenerate
from .nodes.finalizer import finalizer
from config.settings import get_settings

logger = logging.getLogger(__name__)

def get_checkpointer():
    """Service to provide LangGraph checkpointer."""
    settings = get_settings()
    mode = (settings.langgraph_checkpointer or "memory").lower()

    if mode == "memory":
        from langgraph.checkpoint.memory import InMemorySaver
        return InMemorySaver()
    
    if mode == "postgres":
        if not settings.langgraph_postgres_url:
            return None
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            # Note: In a production modular app, this connection would be managed 
            # by a lifecycle manager. Keeping it simple for this structural shift.
            return PostgresSaver.from_conn_string(settings.langgraph_postgres_url)
        except Exception as e:
            logger.error(f"Postgres checkpointer failure: {e}")
            return None
    return None

@lru_cache(maxsize=1)
def build_campaign_workflow():
    """Assemble modular nodes into a StateGraph."""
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

    checkpointer = get_checkpointer()
    if checkpointer:
        return workflow.compile(checkpointer=checkpointer)
    return workflow.compile()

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
