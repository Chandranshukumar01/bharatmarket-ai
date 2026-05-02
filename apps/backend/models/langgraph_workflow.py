"""LangGraph Agentic Workflow - Proxy for Modular Campaign Package.
Historical monolith refactored to backend/models/campaign/ in Phase 3.
"""

from .campaign.state import CampaignState
from .campaign.graph import build_campaign_workflow, generate_campaign_with_langgraph

__all__ = [
    "CampaignState",
    "build_campaign_workflow",
    "generate_campaign_with_langgraph",
]


# Legacy compatibility exports for health checks and tests
def get_checkpointer():
    from .campaign.graph import get_checkpointer as gc

    return gc()


async def setup_checkpointer():
    pass  # Managed internally in modular graph


def close_checkpointer():
    pass
