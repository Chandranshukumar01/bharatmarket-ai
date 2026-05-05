import unittest.mock as mock

import pytest

from apps.backend.models.campaign.nodes.analyzer import festival_analyzer
from apps.backend.models.campaign.state import CampaignState


@pytest.fixture
def base_state() -> CampaignState:
    return {
        "city": "jaipur",
        "festival": "diwali",
        "business_type": "textiles",
        "budget": 10000,
        "language": "hindi",
        "tone": "balanced",
        "iteration_count": 0,
        "festival_data": {},
        "cultural_context": {},
        "campaign_draft": {},
        "validation_result": {},
        "final_campaign": {},
        "is_demo_mode": False,
        "graph_context": {},
        "similar_campaigns": [],
        "prompt_variant_used": "",
    }


def test_festival_analyzer_basic(base_state):
    # Mock services
    with mock.patch("backend.models.campaign.nodes.analyzer.load_festivals") as mock_load:
        mock_load.return_value = {
            "diwali": {"regional_variations": {"jaipur": {"avg_sales_uplift_percent": 45}}}
        }
        with mock.patch(
            "backend.models.campaign.nodes.analyzer.get_festival_graph_context"
        ) as mock_graph:
            mock_graph.return_value = {"avg_uplift_percent": 50}
            with (
                mock.patch(
                    "backend.models.campaign.nodes.analyzer.query_similar_campaigns"
                ) as mock_query,
                mock.patch(
                    "backend.models.campaign.nodes.analyzer.query_festival_embeddings"
                ) as mock_vector,
            ):
                mock_query.return_value = []
                mock_vector.return_value = []

                result = festival_analyzer(base_state)

                assert result["festival_data"]["avg_uplift_percent"] == 45
                assert result["festival_data"]["festival_key"] == "diwali"
                assert result["graph_context"]["avg_uplift_percent"] == 50


def test_festival_analyzer_fallback(base_state):
    # Test fallback ROI
    base_state["festival"] = "unknown_fest"

    with mock.patch("backend.models.campaign.nodes.analyzer.load_festivals") as mock_load:
        mock_load.return_value = {}
        with (
            mock.patch(
                "backend.models.campaign.nodes.analyzer.query_similar_campaigns"
            ) as mock_query,
            mock.patch(
                "backend.models.campaign.nodes.analyzer.query_festival_embeddings"
            ) as mock_vector,
        ):
            mock_query.return_value = []
            mock_vector.return_value = []

            result = festival_analyzer(base_state)

            # Historical ROI fallback for unknown should be around 0.75 (1.5 / 2.0)
            assert result["festival_data"]["historical_roi"] == 0.75
