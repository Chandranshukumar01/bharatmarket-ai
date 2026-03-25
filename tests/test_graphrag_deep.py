"""Deep behavioral tests for GraphRAG Service.

Coverage Goal: 90%+ for graphrag.py
"""

import pytest
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from backend.services.graphrag import (
    _fetch_from_neo4j,
    get_festival_graph_context,
    GRAPHRAG_QUERIES,
)


# =============================================================================
# Test _fetch_from_neo4j
# =============================================================================

def test_fetch_from_neo4j_success():
    """Test _fetch_from_neo4j success path (Lines 19-60)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_result = MagicMock()
    
    # Mock result data
    mock_result.__getitem__ = MagicMock(side_effect=lambda key: {
        "city": "Jaipur",
        "festival": "Diwali",
        "uplift": 25.0,
        "impact": 5,
        "angle": "Celebrate with lights"
    }.get(key))
    
    mock_session.run.return_value.single.return_value = mock_result
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    result = _fetch_from_neo4j(mock_driver, "Jaipur", "Diwali", "Retail")
    
    assert result is not None
    assert result["city"] == "Jaipur"
    assert result["festival"] == "Diwali"
    assert result["avg_uplift_percent"] == 25.0
    assert result["demand_multiplier"] == 1.5  # 1.0 + 5/10
    assert result["is_simulated"] is False


def test_fetch_from_neo4j_no_result():
    """Test _fetch_from_neo4j when no result found (Lines 44-60)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    
    mock_session.run.return_value.single.return_value = None
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    result = _fetch_from_neo4j(mock_driver, "Jaipur", "Diwali", "Retail")
    
    assert result is None


def test_fetch_from_neo4j_exception():
    """Test _fetch_from_neo4j handles exception (Lines 57-59)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    
    mock_session.run.side_effect = Exception("Neo4j connection failed")
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graphrag.logger") as mock_logger:
        result = _fetch_from_neo4j(mock_driver, "Jaipur", "Diwali", "Retail")
        
        assert result is None
        mock_logger.warning.assert_called_once()


# =============================================================================
# Test get_festival_graph_context - Neo4j Path
# =============================================================================

@patch("backend.services.graphrag.get_neo4j_driver")
def test_get_festival_graph_context_neo4j_success(mock_get_driver):
    """Test get_festival_graph_context with Neo4j success (Lines 67-75)."""
    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver
    
    with patch("backend.services.graphrag._fetch_from_neo4j") as mock_fetch:
        mock_fetch.return_value = {
            "city": "Jaipur",
            "festival": "Diwali",
            "avg_uplift_percent": 30.0,
            "is_simulated": False
        }
        
        with patch("backend.services.graphrag.logger"):
            result = get_festival_graph_context(
                city="Jaipur",
                festival="Diwali",
                business_type="Retail"
            )
            
            assert result["is_simulated"] is False
            assert result["city"] == "Jaipur"


@patch("backend.services.graphrag.get_neo4j_driver")
def test_get_festival_graph_context_neo4j_no_data(mock_get_driver):
    """Test get_festival_graph_context when Neo4j returns no data (Lines 71-78)."""
    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver
    
    with patch("backend.services.graphrag._fetch_from_neo4j", return_value=None):
        with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": ["diwali"]}}):
            with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": ["diwali"], "festival_sensitivity": "high", "key_emotions": ["joy", "excitement"]}}):
                with patch("backend.services.graphrag.logger"):
                    result = get_festival_graph_context(
                        city="Jaipur",
                        festival="Diwali",
                        business_type="Retail"
                    )
                    
                    # Should fall back to simulation
                    assert result["is_simulated"] is True


@patch("backend.services.graphrag.get_neo4j_driver")
def test_get_festival_graph_context_neo4j_exception(mock_get_driver):
    """Test get_festival_graph_context when Neo4j raises exception (Lines 76-77)."""
    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver
    
    with patch("backend.services.graphrag._fetch_from_neo4j", side_effect=Exception("DB Error")):
        with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": ["diwali"]}}):
            with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": ["diwali"], "festival_sensitivity": "high", "key_emotions": ["joy"]}}):
                with patch("backend.services.graphrag.logger") as mock_logger:
                    result = get_festival_graph_context(
                        city="Jaipur",
                        festival="Diwali",
                        business_type="Retail"
                    )
                    
                    # Should fall back to simulation
                    assert result["is_simulated"] is True
                    mock_logger.warning.assert_called_once()


# =============================================================================
# Test get_festival_graph_context - Simulation Path
# =============================================================================

@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_simulation_no_driver(mock_get_driver):
    """Test get_festival_graph_context with no driver - simulation (Lines 79-91)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": ["diwali"], "key_sectors": ["Handicrafts", "Textiles"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": ["diwali"], "festival_sensitivity": "high", "key_emotions": ["joy", "excitement"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                assert result["is_simulated"] is True
                assert result["city"] == "Jaipur"
                assert result["festival"] == "Diwali"


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_no_config(mock_get_driver):
    """Test get_festival_graph_context with missing config (Lines 90-91)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Unknown",
                    festival="Unknown",
                    business_type="Unknown"
                )
                
                assert result["is_simulated"] is True
                assert "error" in result


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_city_festival_match(mock_get_driver):
    """Test simulation with city-festival match (Lines 98-101)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": ["diwali"], "key_sectors": ["Handicrafts"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": [], "festival_sensitivity": "medium", "key_emotions": ["joy"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                # Base 15 + 10 for city-festival match = 25
                assert result["avg_uplift_percent"] == 25.0
                # Base 1.2 + 0.3 for match = 1.5
                assert result["demand_multiplier"] == 1.5


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_business_festival_match(mock_get_driver):
    """Test simulation with business-festival match (Lines 104-107)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": [], "key_sectors": ["Handicrafts"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": ["diwali"], "festival_sensitivity": "medium", "key_emotions": ["joy"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                # Base 15 + 20 for business-festival match = 35
                assert result["avg_uplift_percent"] == 35.0
                # Base 1.2 + 1.0 for match = 2.2
                assert result["demand_multiplier"] == 2.2


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_sensitivity_very_high(mock_get_driver):
    """Test simulation with very_high sensitivity (Lines 111-112)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": [], "key_sectors": ["Handicrafts"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": [], "festival_sensitivity": "very_high", "key_emotions": ["joy"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                # Base 1.2 * 1.5 for very_high sensitivity = 1.8
                assert result["demand_multiplier"] == 1.8


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_sensitivity_high(mock_get_driver):
    """Test simulation with high sensitivity (Lines 113-114)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": [], "key_sectors": ["Handicrafts"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": [], "festival_sensitivity": "high", "key_emotions": ["joy"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                # Base 1.2 * 1.2 for high sensitivity = 1.44 -> rounded to 1.4
                assert result["demand_multiplier"] == 1.4


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_messaging_angle(mock_get_driver):
    """Test simulation messaging angle generation (Lines 116-119)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": [], "key_sectors": ["Handicrafts", "Textiles", "Jewelry"], "cultural_notes": {"communication_style": "warm and friendly"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": [], "festival_sensitivity": "medium", "key_emotions": ["joy", "excitement", "celebration"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                assert "messaging_angle" in result
                assert "joy" in result["messaging_angle"]
                assert "excitement" in result["messaging_angle"]
                assert "warm and friendly" in result["messaging_angle"]


@patch("backend.services.graphrag.get_neo4j_driver", return_value=None)
def test_get_festival_graph_context_summary(mock_get_driver):
    """Test simulation summary generation (Lines 127-131)."""
    with patch("backend.services.graphrag.CITY_CONFIG", {"jaipur": {"key_festivals": [], "key_sectors": ["Handicrafts", "Textiles", "Jewelry"], "cultural_notes": {"communication_style": "respectful"}}}):
        with patch("backend.services.graphrag.BUSINESS_CONFIG", {"retail": {"peak_festivals": [], "festival_sensitivity": "medium", "key_emotions": ["joy"]}}):
            with patch("backend.services.graphrag.logger"):
                result = get_festival_graph_context(
                    city="Jaipur",
                    festival="Diwali",
                    business_type="Retail"
                )
                
                assert "summary" in result
                assert "Avg uplift" in result["summary"]
                assert "Demand multiplier" in result["summary"]
                assert "Top products" in result["summary"]


# =============================================================================
# Test GRAPHRAG_QUERIES Metric
# =============================================================================

def test_graphrag_queries_metric():
    """Test GRAPHRAG_QUERIES counter is defined (Lines 12-16)."""
    assert GRAPHRAG_QUERIES is not None
    # Prometheus truncates the _total suffix
    assert "graphrag_queries" in GRAPHRAG_QUERIES._name
