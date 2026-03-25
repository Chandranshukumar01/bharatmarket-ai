"""Deep behavioral tests for Graph Attribution Service.

Coverage Goal: 90%+ for graph_attribution.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from backend.services.graph_attribution import (
    init_attribution_schema,
    record_saw_campaign,
    record_purchase,
    record_campaign_node,
)


# =============================================================================
# Test init_attribution_schema
# =============================================================================

@pytest.mark.asyncio
async def test_init_attribution_schema_success():
    """Test init_attribution_schema creates constraints and indexes (Lines 12-38)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        with patch("backend.services.graph_attribution.logger") as mock_logger:
            await init_attribution_schema()
            
            # Should create 4 constraints and 2 indexes
            assert mock_session.run.call_count == 6
            mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_init_attribution_schema_no_driver():
    """Test init_attribution_schema when no Neo4j driver (Lines 14-17)."""
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=None):
        with patch("backend.services.graph_attribution.logger") as mock_logger:
            await init_attribution_schema()
            
            mock_logger.warning.assert_called_once()


# =============================================================================
# Test record_saw_campaign
# =============================================================================

@pytest.mark.asyncio
async def test_record_saw_campaign_success():
    """Test record_saw_campaign creates relationships (Lines 41-79)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        await record_saw_campaign(
            customer_id="cust_123",
            campaign_id="camp_456",
            customer_data={"email": "test@example.com"},
            campaign_data={"name": "Diwali Sale"},
            engagement_data={"open_rate": 0.8, "click_rate": 0.3, "score": 0.5}
        )
        
        mock_session.run.assert_called_once()
        call_args = mock_session.run.call_args
        assert "cust_123" in str(call_args)
        assert "camp_456" in str(call_args)


@pytest.mark.asyncio
async def test_record_saw_campaign_no_driver():
    """Test record_saw_campaign when no Neo4j driver (Lines 49-51)."""
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=None):
        # Should not raise
        await record_saw_campaign(
            customer_id="cust_123",
            campaign_id="camp_456"
        )


@pytest.mark.asyncio
async def test_record_saw_campaign_defaults():
    """Test record_saw_campaign with default values (Lines 53-78)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        await record_saw_campaign(
            customer_id="cust_123",
            campaign_id="camp_456"
        )
        
        call_args = mock_session.run.call_args
        # Check default engagement values
        assert call_args[1]["open_rate"] == 0.0
        assert call_args[1]["click_rate"] == 0.0
        assert call_args[1]["engagement_score"] == 0.1
        assert call_args[1]["customer_props"] == {}
        assert call_args[1]["campaign_props"] == {}


# =============================================================================
# Test record_purchase
# =============================================================================

@pytest.mark.asyncio
async def test_record_purchase_success():
    """Test record_purchase creates purchase relationships (Lines 82-116)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        await record_purchase(
            customer_id="cust_123",
            purchase_id="purchase_789",
            amount=99.99,
            product_id="prod_456",
            product_data={"name": "Diwali Diyas", "category": "Decorations"}
        )
        
        mock_session.run.assert_called_once()
        call_args = mock_session.run.call_args
        assert call_args[1]["customer_id"] == "cust_123"
        assert call_args[1]["purchase_id"] == "purchase_789"
        assert call_args[1]["amount"] == 99.99
        assert call_args[1]["product_id"] == "prod_456"


@pytest.mark.asyncio
async def test_record_purchase_no_driver():
    """Test record_purchase when no Neo4j driver (Lines 90-92)."""
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=None):
        # Should not raise
        await record_purchase(
            customer_id="cust_123",
            purchase_id="purchase_789",
            amount=99.99,
            product_id="prod_456"
        )


@pytest.mark.asyncio
async def test_record_purchase_defaults():
    """Test record_purchase with default product data (Lines 112)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        await record_purchase(
            customer_id="cust_123",
            purchase_id="purchase_789",
            amount=99.99,
            product_id="prod_456"
        )
        
        call_args = mock_session.run.call_args
        assert call_args[1]["product_props"] == {}


# =============================================================================
# Test record_campaign_node
# =============================================================================

@pytest.mark.asyncio
async def test_record_campaign_node_success():
    """Test record_campaign_node creates/updates campaign (Lines 119-131)."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=False)
    
    campaign_data = {
        "name": "Diwali Sale 2024",
        "festival": "Diwali",
        "city": "Jaipur",
        "budget": 50000
    }
    
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=mock_driver):
        await record_campaign_node("campaign_123", campaign_data)
        
        mock_session.run.assert_called_once()
        call_args = mock_session.run.call_args
        assert call_args[1]["campaign_id"] == "campaign_123"
        assert call_args[1]["campaign_props"] == campaign_data


@pytest.mark.asyncio
async def test_record_campaign_node_no_driver():
    """Test record_campaign_node when no Neo4j driver (Lines 121-123)."""
    with patch("backend.services.graph_attribution.get_neo4j_driver", return_value=None):
        # Should not raise
        await record_campaign_node("campaign_123", {"name": "Test"})
