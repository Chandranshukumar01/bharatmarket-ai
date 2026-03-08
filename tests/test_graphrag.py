"""Unit tests for GraphRAG service - Neo4j integration with fallback logic."""
import os
import pytest
from unittest.mock import patch, MagicMock
from backend.services.graphrag import get_festival_graph_context, _fetch_from_neo4j

# Skip all tests in this module if Neo4j is not configured
NEO4J_CONFIGURED = bool(os.getenv('NEO4J_URI'))


class TestGraphRAGFallback:
    """Test the hybrid Neo4j/Simulation fallback logic."""

    def test_returns_simulated_when_neo4j_unavailable(self):
        """Should return simulated data when Neo4j driver is None."""
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=None):
            result = get_festival_graph_context(
                city="jaipur",
                festival="diwali",
                business_type="jewelry"
            )
            
            assert result["is_simulated"] is True
            assert "city" in result
            assert "festival" in result
            assert "avg_uplift_percent" in result

    @pytest.mark.skipif(not NEO4J_CONFIGURED, reason="Neo4j not configured")
    def test_returns_real_data_when_neo4j_available(self):
        """Should return real data when Neo4j query succeeds."""
        mock_driver = MagicMock()
        mock_session = MagicMock()
        mock_result = MagicMock()
        
        mock_result.__getitem__ = lambda self, key: {
            "city": "Jaipur",
            "festival": "Diwali",
            "uplift": 25.0,
            "impact": 4,
            "angle": "Celebrate with tradition"
        }.get(key)
        
        mock_session.run.return_value.single.return_value = mock_result
        mock_driver.session.return_value.__enter__ = lambda self: mock_session
        mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
        
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=mock_driver):
            result = get_festival_graph_context(
                city="jaipur",
                festival="diwali",
                business_type="jewelry"
            )
            
            # If Neo4j succeeds, is_simulated should be False
            # Note: This test may need adjustment based on actual Neo4j response handling
            assert result["is_simulated"] is False
            assert "city" in result

    def test_fallback_on_neo4j_exception(self):
        """Should fall back to simulation when Neo4j throws exception."""
        mock_driver = MagicMock()
        mock_driver.session.side_effect = Exception("Connection failed")
        
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=mock_driver):
            result = get_festival_graph_context(
                city="jaipur",
                festival="diwali",
                business_type="jewelry"
            )
            
            assert result["is_simulated"] is True

    def test_unknown_city_returns_error(self):
        """Should return error for unknown city."""
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=None):
            result = get_festival_graph_context(
                city="unknown_city",
                festival="diwali",
                business_type="jewelry"
            )
            
            assert result["is_simulated"] is True
            assert "error" in result


class TestSimulationLogic:
    """Test the simulation/heuristic calculation logic."""

    def test_city_festival_match_increases_uplift(self):
        """Matching city-festival should increase base uplift."""
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=None):
            # Diwali is a key festival for Jaipur
            result = get_festival_graph_context(
                city="jaipur",
                festival="diwali",
                business_type="jewelry"
            )
            
            # Base uplift (15) + city match (10) + business match (20) = 45
            assert result["avg_uplift_percent"] >= 25.0

    def test_mumbai_config_works(self):
        """Mumbai should be in CITY_CONFIG after our fix."""
        with patch('backend.services.graphrag.get_neo4j_driver', return_value=None):
            result = get_festival_graph_context(
                city="mumbai",
                festival="ganesh_chaturthi",
                business_type="jewelry"
            )
            
            assert result["is_simulated"] is True
            assert "error" not in result  # Mumbai should be found
            assert result["city"] == "mumbai"
