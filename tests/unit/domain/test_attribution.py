"""Tests for backend.domain.analytics.attribution module.

This module tests the AttributionService class and related functions for
calculating revenue attribution across different models (linear, position,
time_decay, data_driven).
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def mock_neo4j_driver():
    """Create a mock Neo4j driver."""
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value = mock_session
    return mock_driver, mock_session


@pytest.fixture
def sample_journey():
    """Sample customer journey data."""
    return {
        "touchpoints": [
            {
                "id": "camp1",
                "name": "Email Campaign",
                "timestamp": "2024-01-01T10:00:00Z",
                "score": 0.8,
            },
            {
                "id": "camp2",
                "name": "Social Media",
                "timestamp": "2024-01-05T14:00:00Z",
                "score": 0.6,
            },
            {
                "id": "camp3",
                "name": "Google Ads",
                "timestamp": "2024-01-10T09:00:00Z",
                "score": 0.9,
            },
        ],
        "purchases": [
            {
                "id": "pur1",
                "amount": 1000.0,
                "timestamp": "2024-01-15T12:00:00Z",
                "product": "Product A",
            },
        ],
    }


# ============================================================================
# Tests for AttributionService initialization
# ============================================================================


@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
def test_attribution_service_init(mock_get_driver):
    """Test AttributionService initialization."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    assert service.driver == mock_driver


# ============================================================================
# Tests for get_customer_journey
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_get_customer_journey_no_driver(mock_get_driver):
    """Test get_customer_journey returns empty dict when no driver."""
    from backend.domain.analytics.attribution import AttributionService

    mock_get_driver.return_value = None

    service = AttributionService()
    result = await service.get_customer_journey("cust123")

    assert result == {}


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_get_customer_journey_success(mock_get_driver):
    """Test get_customer_journey with valid data."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_result = MagicMock()

    mock_driver.session.return_value.__enter__ = AsyncMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = AsyncMock(return_value=None)
    mock_session.run.return_value.single.return_value = {
        "touchpoints": [{"id": "camp1", "name": "Test"}],
        "purchases": [{"id": "pur1", "amount": 500}],
    }
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    # Need to patch asyncio.to_thread for sync neo4j calls
    with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread:
        mock_to_thread.return_value = {
            "touchpoints": [{"id": "camp1", "name": "Test"}],
            "purchases": [{"id": "pur1", "amount": 500}],
        }
        result = await service.get_customer_journey("cust123")

    assert "touchpoints" in result
    assert "purchases" in result


# ============================================================================
# Tests for calculate_attribution with linear model
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_linear_no_journey(mock_get_driver):
    """Test calculate_attribution returns empty list when no journey."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    # Patch get_customer_journey to return empty
    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = {}
        result = await service.calculate_attribution("cust123", model="linear")

    assert result == []


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_linear_no_purchases(mock_get_driver):
    """Test calculate_attribution returns empty list when no purchases."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = {"touchpoints": [{"id": "camp1"}], "purchases": []}
        result = await service.calculate_attribution("cust123", model="linear")

    assert result == []


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_linear_success(mock_get_driver):
    """Test calculate_attribution with linear model."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email"},
            {"id": "camp2", "name": "Social"},
            {"id": "camp3", "name": "Ads"},
        ],
        "purchases": [{"amount": 900.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="linear")

    # Linear model: equal credit to all touchpoints
    assert len(result) == 3
    assert result[0]["credit"] == pytest.approx(1 / 3, abs=0.01)
    assert result[0]["attributed_revenue"] == pytest.approx(300.0, abs=0.1)


# ============================================================================
# Tests for calculate_attribution with position model
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_position_single_touchpoint(mock_get_driver):
    """Test position model with single touchpoint."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [{"id": "camp1", "name": "Email"}],
        "purchases": [{"amount": 1000.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="position")

    assert len(result) == 1
    assert result[0]["credit"] == 1.0
    assert result[0]["attributed_revenue"] == 1000.0


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_position_two_touchpoints(mock_get_driver):
    """Test position model with two touchpoints."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email"},
            {"id": "camp2", "name": "Social"},
        ],
        "purchases": [{"amount": 1000.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="position")

    assert len(result) == 2
    assert result[0]["credit"] == 0.5
    assert result[1]["credit"] == 0.5


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_position_multiple(mock_get_driver):
    """Test position model with multiple touchpoints (40/40/20 split)."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email"},  # First - 40%
            {"id": "camp2", "name": "Social"},  # Middle - 10%
            {"id": "camp3", "name": "Ads"},  # Middle - 10%
            {"id": "camp4", "name": "Search"},  # Last - 40%
        ],
        "purchases": [{"amount": 1000.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="position")

    assert len(result) == 4
    assert result[0]["credit"] == 0.4  # First
    assert result[3]["credit"] == 0.4  # Last
    # Middle touchpoints split 20%: 0.2 / 2 = 0.1 each
    assert result[1]["credit"] == pytest.approx(0.1, abs=0.01)
    assert result[2]["credit"] == pytest.approx(0.1, abs=0.01)


# ============================================================================
# Tests for calculate_attribution with time_decay model
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_time_decay(mock_get_driver):
    """Test calculate_attribution with time_decay model."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email", "timestamp": "2024-01-01T10:00:00Z"},
            {
                "id": "camp2",
                "name": "Social",
                "timestamp": "2024-01-08T10:00:00Z",
            },  # 7 days later
        ],
        "purchases": [{"amount": 1000.0, "timestamp": "2024-01-15T12:00:00Z"}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="time_decay")

    assert len(result) == 2
    # Later touchpoint should get more credit (closer to purchase)
    assert result[1]["credit"] > result[0]["credit"]
    # Credits should sum to approximately 1.0
    total_credit = sum(r["credit"] for r in result)
    assert total_credit == pytest.approx(1.0, abs=0.01)


# ============================================================================
# Tests for calculate_attribution with data_driven model
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_data_driven(mock_get_driver):
    """Test calculate_attribution with data_driven model."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email", "score": 0.8},
            {"id": "camp2", "name": "Social", "score": 0.2},
        ],
        "purchases": [{"amount": 1000.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="data_driven")

    assert len(result) == 2
    # Credit proportional to engagement scores (0.8 vs 0.2 = 4:1 ratio)
    assert result[0]["credit"] == pytest.approx(0.8, abs=0.01)
    assert result[1]["credit"] == pytest.approx(0.2, abs=0.01)


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_calculate_attribution_data_driven_zero_scores(mock_get_driver):
    """Test data_driven model with zero scores."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    journey = {
        "touchpoints": [
            {"id": "camp1", "name": "Email", "score": 0},
            {"id": "camp2", "name": "Social", "score": 0},
        ],
        "purchases": [{"amount": 1000.0}],
    }

    with patch.object(
        service, "get_customer_journey", new_callable=AsyncMock
    ) as mock_journey:
        mock_journey.return_value = journey
        result = await service.calculate_attribution("cust123", model="data_driven")

    # Should not error and should return equal distribution when total is 0
    assert len(result) == 2
    # Both get equal credit when total weight is 0 (division by 1.0 protection)


# ============================================================================
# Tests for get_campaign_revenue_impact
# ============================================================================


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_get_campaign_revenue_impact_no_driver(mock_get_driver):
    """Test get_campaign_revenue_impact returns empty dict when no driver."""
    from backend.domain.analytics.attribution import AttributionService

    mock_get_driver.return_value = None

    service = AttributionService()
    result = await service.get_campaign_revenue_impact("camp123")

    assert result == {}


@pytest.mark.asyncio
@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
async def test_get_campaign_revenue_impact_success(mock_get_driver):
    """Test get_campaign_revenue_impact returns model variances."""
    from backend.domain.analytics.attribution import AttributionService

    mock_driver = MagicMock()
    mock_session = MagicMock()

    mock_driver.session.return_value.__enter__ = AsyncMock(return_value=mock_session)
    mock_driver.session.return_value.__exit__ = AsyncMock(return_value=None)
    mock_session.run.return_value.single.return_value = {
        "total_potential_revenue": 10000.0
    }
    mock_get_driver.return_value = mock_driver

    service = AttributionService()

    with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread:
        mock_to_thread.return_value = 10000.0
        result = await service.get_campaign_revenue_impact("camp123")

    assert "linear" in result
    assert "time_decay" in result
    assert "position_based" in result
    assert "data_driven" in result
    # Check model variance multipliers are applied
    assert result["linear"] == 10000.0 * 0.8
    assert result["time_decay"] == 10000.0 * 0.75
    assert result["position_based"] == 10000.0 * 0.85
    assert result["data_driven"] == 10000.0 * 0.9


# ============================================================================
# Tests for get_attribution_service function
# ============================================================================


@pytest.mark.unit
@patch("backend.domain.analytics.attribution.get_neo4j_driver")
def test_get_attribution_service(mock_get_driver):
    """Test get_attribution_service returns AttributionService instance."""
    from backend.domain.analytics.attribution import (
        get_attribution_service,
        AttributionService,
    )

    mock_driver = MagicMock()
    mock_get_driver.return_value = mock_driver

    service = get_attribution_service()

    assert isinstance(service, AttributionService)
