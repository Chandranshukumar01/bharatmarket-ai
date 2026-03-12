import operator
from typing import Annotated, Any, Dict, List, TypedDict

class CampaignState(TypedDict):
    """Modular state for campaign generation workflow."""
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
    is_demo_mode: bool
    
    graph_context: Dict[str, Any]
    similar_campaigns: List[Any]
    
    # Metadata
    iteration_count: Annotated[int, operator.add]
    prompt_variant_used: str
