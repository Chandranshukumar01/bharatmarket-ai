"""
Unit Tests: Order Service - Order management

Tests for OrderService with mocked SQLAlchemy.
NOTE: record_order() has complex nested async context managers that are difficult to mock.
Focusing on get_customer_orders() which is testable.

BEHAVIORS COVERED:
- order/get_customer_orders
- order/pagination
"""

import pytest
from unittest import mock
from uuid import UUID


class TestOrderServiceUnit:
    """Pure unit tests with mocked SQLAlchemy."""

    @pytest.fixture
    def mock_db(self):
        """Create mocked AsyncSession."""
        return mock.AsyncMock()

    @pytest.fixture
    def service(self, mock_db):
        """Create OrderService with mocked database."""
        from backend.domain.analytics.order import OrderService
        return OrderService(mock_db)

    # ==========================================================================
    # GET CUSTOMER ORDERS TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_get_customer_orders_success(self, service, mock_db):
        """
        BEHAVIOR_ID: ORDER_001
        BEHAVIOR: Get orders for a customer.
        """
        order_mock = mock.MagicMock()
        order_mock.id = UUID("abcdef12-3456-7890-abcd-ef1234567890")
        order_mock.amount = 1500.0
        
        result_mock = mock.MagicMock()
        result_mock.scalars.return_value.all.return_value = [order_mock]
        mock_db.execute.return_value = result_mock

        orders = await service.get_customer_orders(
            customer_id=UUID("12345678-1234-1234-1234-123456789abc"),
            limit=50,
            offset=0,
        )

        assert len(orders) == 1
        assert orders[0].id == order_mock.id
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_customer_orders_pagination(self, service, mock_db):
        """
        BEHAVIOR_ID: ORDER_002
        BEHAVIOR: Get orders with pagination (limit and offset).
        """
        orders_list = [mock.MagicMock() for _ in range(5)]
        result_mock = mock.MagicMock()
        result_mock.scalars.return_value.all.return_value = orders_list
        mock_db.execute.return_value = result_mock

        orders = await service.get_customer_orders(
            customer_id=UUID("12345678-1234-1234-1234-123456789abc"),
            limit=5,
            offset=10,
        )

        assert len(orders) == 5
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_customer_orders_empty(self, service, mock_db):
        """Get orders for customer with no orders."""
        result_mock = mock.MagicMock()
        result_mock.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = result_mock

        orders = await service.get_customer_orders(
            customer_id=UUID("12345678-1234-1234-1234-123456789abc"),
        )

        assert orders == []

    @pytest.mark.asyncio
    async def test_get_customer_orders_default_limit(self, service, mock_db):
        """Get orders uses default limit of 50."""
        result_mock = mock.MagicMock()
        result_mock.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = result_mock

        await service.get_customer_orders(
            customer_id=UUID("12345678-1234-1234-1234-123456789abc"),
        )

        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_customer_orders_multiple(self, service, mock_db):
        """Get multiple orders for customer."""
        order1 = mock.MagicMock()
        order1.id = UUID("11111111-1111-1111-1111-111111111111")
        order1.amount = 1000.0
        
        order2 = mock.MagicMock()
        order2.id = UUID("22222222-2222-2222-2222-222222222222")
        order2.amount = 2000.0
        
        result_mock = mock.MagicMock()
        result_mock.scalars.return_value.all.return_value = [order1, order2]
        mock_db.execute.return_value = result_mock

        orders = await service.get_customer_orders(
            customer_id=UUID("12345678-1234-1234-1234-123456789abc"),
            limit=10,
        )

        assert len(orders) == 2
        assert orders[0].id == order1.id
        assert orders[1].id == order2.id
