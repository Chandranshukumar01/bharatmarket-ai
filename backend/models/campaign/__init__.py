"""
Campaign models with lazy-loaded graph construction.
2026 Optimization: Deferred graph building reduces import time by ~800ms.
"""
from .state import CampaignState

# Deferred imports for heavy graph modules
_campaign_workflow_instance = None
_generate_with_langgraph_instance = None

def build_campaign_workflow():
    """
    Build campaign workflow graph - lazy loaded to reduce import overhead.
    
    Returns compiled LangGraph workflow for campaign generation.
    First call triggers heavy imports (~800ms), subsequent calls use cached instance.
    """
    global _campaign_workflow_instance
    if _campaign_workflow_instance is None:
        from .graph import build_campaign_workflow as _build_workflow
        _campaign_workflow_instance = _build_workflow()
    return _campaign_workflow_instance

def generate_campaign_with_langgraph(*args, **kwargs):
    """
    Generate campaign using LangGraph - lazy loaded.
    
    Wraps the actual implementation to defer heavy imports until first use.
    """
    global _generate_with_langgraph_instance
    if _generate_with_langgraph_instance is None:
        from .graph import generate_campaign_with_langgraph as _generate
        _generate_with_langgraph_instance = _generate
    return _generate_with_langgraph_instance(*args, **kwargs)

__all__ = ["CampaignState", "build_campaign_workflow", "generate_campaign_with_langgraph"]
