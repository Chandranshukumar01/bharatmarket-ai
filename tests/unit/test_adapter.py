import pytest
from backend.models.campaign.nodes.adapter import cultural_adapter
from backend.models.campaign.state import CampaignState

def test_cultural_adapter_mapping():
    state = {
        "city": "jaipur",
        "language": "hindi",
        "cultural_context": {}
    }
    
    # Mock config loader
    with pytest.MonkeyPatch.context() as mp:
        import backend.models.campaign.nodes.adapter as adapter_mod
        mp.setattr(adapter_mod, "load_cities", lambda: {
            "jaipur": {
                "cultural_context": {
                    "communication_style": {"tone": "polite"}
                }
            }
        })
        
        result = cultural_adapter(state)
        assert result["cultural_context"]["tone"] == "polite"
