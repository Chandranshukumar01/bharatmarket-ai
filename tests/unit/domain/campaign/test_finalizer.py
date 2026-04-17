import pytest
from backend.models.campaign.nodes.finalizer import finalizer

def test_finalizer_packaging():
    state = {
        "campaign_draft": {"whatsapp_text": "Festive Sale"},
        "validation_result": {"score": 0.88},
        "festival_data": {"historical_roi": 3.5},
        "budget": 5000,
        "is_demo_mode": False
    }
    
    result = finalizer(state)
    final = result["final_campaign"]
    
    assert final["message"] == "Festive Sale"
    assert final["cultural_score"] == 0.88
    assert final["expected_roi"] == 3.5
    assert final["budget_allocation"]["whatsapp"] == 2000 # 40% of 5000
