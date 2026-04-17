"""Tests for backend.domain.analytics.graph_attribution module.

This module tests Neo4j graph operations for revenue attribution including
schema initialization, recording customer touchpoints, purchases, and campaigns.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock


# ============================================================================
# Tests for init_attribution_schema
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_init_attribution_schema_no_driver(mock_get_driver):
    """Test schema initialization when no Neo4j driver available."""
    from backend.domain.analytics.graph_attribution import init_attribution_schema
    
    mock_get_driver.return_value = None
    
    # Should not raise error
    await init_attribution_schema()
    
    # Driver should have been checked
    mock_get_driver.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_init_attribution_schema_success(mock_get_driver):
    """Test successful schema initialization."""
    from backend.domain.analytics.graph_attribution import init_attribution_schema
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await init_attribution_schema()
    
    # Should create constraints
    calls = mock_session.run.call_args_list
    assert any("CREATE CONSTRAINT" in str(call) for call in calls)
    assert any("Customer" in str(call) for call in calls)
    assert any("Campaign" in str(call) for call in calls)


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_init_attribution_schema_creates_indexes(mock_get_driver):
    """Test that schema initialization creates indexes."""
    from backend.domain.analytics.graph_attribution import init_attribution_schema
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await init_attribution_schema()
    
    # Should create indexes
    calls = mock_session.run.call_args_list
    assert any("CREATE INDEX" in str(call) for call in calls)


# ============================================================================
# Tests for record_saw_campaign
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_saw_campaign_no_driver(mock_get_driver):
    """Test recording campaign view when no driver available."""
    from backend.domain.analytics.graph_attribution import record_saw_campaign
    
    mock_get_driver.return_value = None
    
    # Should not raise error
    await record_saw_campaign("cust1", "camp1")


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_saw_campaign_success(mock_get_driver):
    """Test successfully recording campaign view."""
    from backend.domain.analytics.graph_attribution import record_saw_campaign
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_saw_campaign(
        customer_id="cust123",
        campaign_id="camp456",
        customer_data={"email": "test@test.com"},
        campaign_data={"name": "Diwali Sale"},
        engagement_data={"open_rate": 0.8, "click_rate": 0.3, "score": 0.5}
    )
    
    # Should execute MERGE query
    mock_session.run.assert_called_once()
    call_args = mock_session.run.call_args
    
    # Check parameters were passed
    assert call_args[1]["customer_id"] == "cust123"
    assert call_args[1]["campaign_id"] == "camp456"
    assert call_args[1]["open_rate"] == 0.8
    assert call_args[1]["click_rate"] == 0.3


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_saw_campaign_minimal_data(mock_get_driver):
    """Test recording campaign view with minimal data."""
    from backend.domain.analytics.graph_attribution import record_saw_campaign
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_saw_campaign("cust1", "camp1")
    
    mock_session.run.assert_called_once()
    call_args = mock_session.run.call_args
    
    # Should have default values for optional params
    assert call_args[1]["customer_props"] == {}
    assert call_args[1]["campaign_props"] == {}
    assert call_args[1]["engagement_score"] == 0.1  # Default


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_saw_campaign_merges_nodes(mock_get_driver):
    """Test that MERGE creates nodes if they don't exist."""
    from backend.domain.analytics.graph_attribution import record_saw_campaign
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_saw_campaign("cust1", "camp1")
    
    call_args = mock_session.run.call_args
    query = call_args[0][0]
    
    # Query should use MERGE for idempotent operations
    assert "MERGE" in query
    assert "(c:Customer" in query
    assert "(ca:Campaign" in query


# ============================================================================
# Tests for record_purchase
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_purchase_no_driver(mock_get_driver):
    """Test recording purchase when no driver available."""
    from backend.domain.analytics.graph_attribution import record_purchase
    
    mock_get_driver.return_value = None
    
    # Should not raise error
    await record_purchase("cust1", "pur1", 100.0, "prod1")


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_purchase_success(mock_get_driver):
    """Test successfully recording purchase."""
    from backend.domain.analytics.graph_attribution import record_purchase
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_purchase(
        customer_id="cust123",
        purchase_id="pur456",
        amount=999.99,
        product_id="prod789",
        product_data={"name": "Widget", "category": "Electronics"}
    )
    
    mock_session.run.assert_called_once()
    call_args = mock_session.run.call_args
    
    assert call_args[1]["customer_id"] == "cust123"
    assert call_args[1]["purchase_id"] == "pur456"
    assert call_args[1]["amount"] == 999.99
    assert call_args[1]["product_id"] == "prod789"


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_purchase_creates_relationships(mock_get_driver):
    """Test that purchase recording creates proper relationships."""
    from backend.domain.analytics.graph_attribution import record_purchase
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_purchase("cust1", "pur1", 100.0, "prod1")
    
    call_args = mock_session.run.call_args
    query = call_args[0][0]
    
    # Should create Customer -[:MADE]-> Purchase relationship
    assert "[:MADE]" in query
    # Should create Purchase -[:OF]-> Product relationship
    assert "[:OF]" in query


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_purchase_sets_timestamp(mock_get_driver):
    """Test that purchase recording sets timestamp."""
    from backend.domain.analytics.graph_attribution import record_purchase
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_purchase("cust1", "pur1", 100.0, "prod1")
    
    call_args = mock_session.run.call_args
    
    # Should have timestamp parameter
    assert "timestamp" in call_args[1]
    # Should be valid ISO format
    timestamp = call_args[1]["timestamp"]
    assert isinstance(timestamp, str)


# ============================================================================
# Tests for record_campaign_node
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_campaign_node_no_driver(mock_get_driver):
    """Test recording campaign node when no driver available."""
    from backend.domain.analytics.graph_attribution import record_campaign_node
    
    mock_get_driver.return_value = None
    
    # Should not raise error
    await record_campaign_node("camp1", {"name": "Test"})


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_campaign_node_success(mock_get_driver):
    """Test successfully recording campaign node."""
    from backend.domain.analytics.graph_attribution import record_campaign_node
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    campaign_data = {
        "name": "Diwali Sale 2024",
        "channel": "email",
        "budget": 50000,
        "start_date": "2024-01-01"
    }
    
    await record_campaign_node("camp123", campaign_data)
    
    mock_session.run.assert_called_once()
    call_args = mock_session.run.call_args
    
    assert call_args[1]["campaign_id"] == "camp123"
    assert call_args[1]["campaign_props"] == campaign_data


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_campaign_node_uses_merge(mock_get_driver):
    """Test that campaign node uses MERGE for upsert."""
    from backend.domain.analytics.graph_attribution import record_campaign_node
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_campaign_node("camp1", {"name": "Test"})
    
    call_args = mock_session.run.call_args
    query = call_args[0][0]
    
    # Should use MERGE
    assert "MERGE" in query
    assert "(ca:Campaign" in query
    assert "SET ca +=" in query


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_campaign_node_empty_data(mock_get_driver):
    """Test recording campaign node with empty data."""
    from backend.domain.analytics.graph_attribution import record_campaign_node
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_campaign_node("camp1", {})
    
    mock_session.run.assert_called_once()
    call_args = mock_session.run.call_args
    assert call_args[1]["campaign_props"] == {}


# ============================================================================
# Tests for type conversion
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_purchase_converts_amount_to_float(mock_get_driver):
    """Test that amount is converted to float."""
    from backend.domain.analytics.graph_attribution import record_purchase
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_purchase("cust1", "pur1", "999.99", "prod1")  # String amount
    
    call_args = mock_session.run.call_args
    # Should be converted to float
    assert call_args[1]["amount"] == 999.99
    assert isinstance(call_args[1]["amount"], float)


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.graph_attribution.get_neo4j_driver")
async def test_record_ids_converted_to_strings(mock_get_driver):
    """Test that IDs are converted to strings."""
    from backend.domain.analytics.graph_attribution import record_saw_campaign
    
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = MagicMock(return_value=None)
    mock_get_driver.return_value = mock_driver
    
    await record_saw_campaign(123, 456)  # Integer IDs
    
    call_args = mock_session.run.call_args
    assert call_args[1]["customer_id"] == "123"
    assert call_args[1]["campaign_id"] == "456"
    assert isinstance(call_args[1]["customer_id"], str)
