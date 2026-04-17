"""Tests for order.py (backend/domain/analytics/order.py)."""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from uuid import uuid4
from datetime import datetime
from backend.domain.analytics.order import OrderService

@pytest.fixture
def mock_db_session():
    """Mock database session."""
    session = AsyncMock()
    # Mock the async context manager for session.begin()
    # begin() returns a context manager, not a coroutine that returns a context manager
    session.begin = MagicMock()
    session.begin.return_value.__aenter__ = AsyncMock(return_value=session)
    session.begin.return_value.__aexit__ = AsyncMock(return_value=None)
    return session

@pytest.fixture
def order_service(mock_db_session):
    """OrderService with mocked DB."""
    return OrderService(db=mock_db_session)

@pytest.mark.unit
@pytest.mark.asyncio
async def test_record_order_success(order_service, mock_db_session):
    """Test recording a valid order."""
    business_id = uuid4()
    customer_id = uuid4()
    amount = 1500.0
    
    # Mock customer retrieval
    mock_customer = MagicMock()
    mock_customer.id = customer_id
    mock_customer.business_id = business_id
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_customer
    mock_db_session.execute.return_value = mock_result
    
    # Patch task_manager.submit to avoid background tasks during test
    with patch('backend.domain.analytics.order.task_manager.submit', new_callable=AsyncMock) as mock_submit:
        order = await order_service.record_order(
            business_id=business_id,
            customer_id=customer_id,
            amount=amount
        )
        
        assert order is not None
        assert order.amount == amount
        assert order.customer_id == customer_id
        
        # Verify DB calls
        assert mock_db_session.add.called
        assert mock_db_session.flush.called
        assert mock_submit.called

@pytest.mark.unit
@pytest.mark.asyncio
async def test_record_order_customer_not_found(order_service, mock_db_session):
    """Test that order fails if customer does not exist."""
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    order = await order_service.record_order(
        business_id=uuid4(),
        customer_id=uuid4(),
        amount=500.0
    )
    
    assert order is None
    assert not mock_db_session.add.called

@pytest.mark.unit
@pytest.mark.asyncio
async def test_record_order_exception_rollback(order_service, mock_db_session):
    """Test that exceptions trigger a rollback."""
    mock_db_session.execute.side_effect = Exception("DB Error")
    
    order = await order_service.record_order(
        business_id=uuid4(),
        customer_id=uuid4(),
        amount=100.0
    )
    
    assert order is None
    assert mock_db_session.rollback.called

@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_customer_orders(order_service, mock_db_session):
    """Test retrieving customer orders."""
    customer_id = uuid4()
    mock_order = MagicMock()
    mock_order.customer_id = customer_id
    
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [mock_order]
    mock_db_session.execute.return_value = mock_result
    
    orders = await order_service.get_customer_orders(customer_id)
    
    assert len(orders) == 1
    assert orders[0].customer_id == customer_id
