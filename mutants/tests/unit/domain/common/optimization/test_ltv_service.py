"""Tests for ltv_service.py (backend/domain/common/optimization/ltv_service.py).

Predictive LTV Service tests.
"""
import pytest
import os
from uuid import UUID
from datetime import datetime, timezone
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.common.optimization.ltv_service import (
    LTVResult,
    LTVService,
    get_ltv_service,
)


@pytest.mark.unit
def test_ltv_result_creation():
    """Test LTVResult model creation."""
    result = LTVResult(
        customer_id="cust_123",
        predicted_90d_spend=15000.0,
        confidence_score=0.85,
        reasoning="High-value customer"
    )
    
    assert result.customer_id == "cust_123"
    assert result.predicted_90d_spend == 15000.0
    assert result.confidence_score == 0.85


@pytest.mark.unit
def test_ltv_service_init():
    """Test LTVService initialization."""
    service = LTVService()
    
    assert hasattr(service, 'settings')
    assert hasattr(service, 'redis')


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_demo_mode():
    """Test LTV prediction in demo mode."""
    service = LTVService()
    
    with patch.dict(os.environ, {"DEMO_MODE": "true"}):
        result = await service.predict_ltv(UUID("12345678-1234-1234-1234-123456789abc"))
        
        assert result is not None
        assert result.customer_id == "12345678-1234-1234-1234-123456789abc"
        assert result.predicted_90d_spend == 12500.0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_from_cache():
    """Test LTV prediction from cache."""
    service = LTVService()
    
    cached_result = LTVResult(
        customer_id="cached_cust",
        predicted_90d_spend=20000.0,
        confidence_score=0.90,
        reasoning="Cached"
    )
    
    mock_redis = MagicMock()
    mock_redis.get.return_value = cached_result.model_dump_json()
    
    with patch.object(service, 'redis', mock_redis):
        result = await service.predict_ltv(UUID("12345678-1234-1234-1234-123456789abc"))
        
        assert result is not None
        assert result.predicted_90d_spend == 20000.0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_no_session():
    """Test LTV prediction when no database session."""
    service = LTVService()
    
    with patch('backend.domain.common.optimization.ltv_service.get_async_session', return_value=None):
        with patch.dict(os.environ, {"DEMO_MODE": "false"}, clear=True):
            result = await service.predict_ltv(UUID("12345678-1234-1234-1234-123456789abc"))
            
            assert result is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_customer_not_found():
    """Test LTV prediction when customer not found."""
    service = LTVService()
    
    mock_session = AsyncMock()
    mock_session.get.return_value = None
    
    with patch('backend.domain.common.optimization.ltv_service.get_async_session', return_value=mock_session):
        with patch.object(mock_session, '__aenter__', return_value=mock_session):
            with patch.object(mock_session, '__aexit__', return_value=None):
                result = await service.predict_ltv(UUID("12345678-1234-1234-1234-123456789abc"))
                
                assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_batch_empty():
    """Test batch LTV prediction with empty list."""
    service = LTVService()
    
    result = await service.predict_ltv_batch([])
    
    assert result == []


@pytest.mark.unit
@pytest.mark.asyncio
async def test_predict_ltv_batch_no_api_key():
    """Test batch LTV prediction without API key."""
    service = LTVService()
    
    with patch.object(service.settings, 'google_api_key', None):
        customers = [{"id": "cust_1", "avg_order_value": 1000}]
        results = await service.predict_ltv_batch(customers)
        
        assert len(results) == 1
        assert results[0].customer_id == "cust_1"


@pytest.mark.unit
def test_extract_rfm():
    """Test RFM data extraction."""
    service = LTVService()
    
    mock_customer = MagicMock()
    mock_customer.id = UUID("12345678-1234-1234-1234-123456789abc")
    mock_customer.total_orders = 10
    mock_customer.total_revenue = 5000.0
    mock_customer.avg_order_value = 500.0
    mock_customer.last_order_at = datetime.now(timezone.utc)
    mock_customer.city_tier = 1
    
    rfm = service._extract_rfm(mock_customer)
    
    assert rfm["id"] == "12345678-1234-1234-1234-123456789abc"
    assert rfm["total_orders"] == 10
    assert rfm["avg_order_value"] == 500.0
    assert rfm["city_tier"] == 1


@pytest.mark.unit
def test_extract_rfm_no_timezone():
    """Test RFM extraction with naive datetime."""
    service = LTVService()
    
    mock_customer = MagicMock()
    mock_customer.id = UUID("12345678-1234-1234-1234-123456789abc")
    mock_customer.total_orders = 5
    mock_customer.total_revenue = 1000.0
    mock_customer.avg_order_value = 200.0
    mock_customer.last_order_at = datetime.now()  # No timezone
    mock_customer.city_tier = 2
    
    rfm = service._extract_rfm(mock_customer)
    
    assert "days_since_last_order" in rfm


@pytest.mark.unit
def test_get_fallback_result_recent_customer():
    """Test fallback result for recent customer."""
    service = LTVService()
    
    rfm = {
        "id": "cust_123",
        "avg_order_value": 1000.0,
        "days_since_last_order": 15,
        "total_orders": 10
    }
    
    result = service._get_fallback_result("cust_123", rfm)
    
    assert result.customer_id == "cust_123"
    assert result.predicted_90d_spend == 1500.0  # 1000 * 1.5
    assert result.confidence_score == 0.3


@pytest.mark.unit
def test_get_fallback_result_old_customer():
    """Test fallback result for old customer."""
    service = LTVService()
    
    rfm = {
        "id": "cust_123",
        "avg_order_value": 1000.0,
        "days_since_last_order": 200,
        "total_orders": 2
    }
    
    result = service._get_fallback_result("cust_123", rfm)
    
    assert result.customer_id == "cust_123"
    assert result.predicted_90d_spend == 100.0  # 1000 * 0.1


@pytest.mark.unit
def test_get_mock_result():
    """Test mock result generation."""
    service = LTVService()
    
    result = service._get_mock_result("test_cust_123")
    
    assert result.customer_id == "test_cust_123"
    assert result.predicted_90d_spend == 12500.0
    assert result.confidence_score == 0.88


@pytest.mark.unit
def test_get_ltv_service_singleton():
    """Test get_ltv_service returns singleton."""
    service1 = get_ltv_service()
    service2 = get_ltv_service()
    
    assert service1 is service2
