"""Comprehensive tests for order_service.py and whatsapp_service.py - Phase 6+ coverage uplift.

Targets:
- order_service.py (112 lines, 0% -> 70%+)
- whatsapp_service.py (107 lines, 0% -> 80%+)
"""

import pytest
from unittest.mock import MagicMock, patch, ANY, AsyncMock
from uuid import UUID
import asyncio
from datetime import datetime


# ============================================================================
# Order Service Tests
# ============================================================================

class TestOrderServiceInit:
    """Tests for OrderService initialization."""

    def test_initialization(self):
        """Test OrderService initialization."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        service = OrderService(mock_db)
        
        assert service.db == mock_db


class TestRecordOrder:
    """Tests for record_order method."""

    @pytest.mark.asyncio
    async def test_record_order_success(self):
        """Test successful order recording."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        mock_customer = MagicMock()
        mock_order = MagicMock()
        mock_order.id = UUID("12345678-1234-1234-1234-123456789abc")
        
        # Mock the database query and execution
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_customer
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.begin = MagicMock(return_value=MagicMock(__aenter__=AsyncMock(), __aexit__=AsyncMock()))
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()
        mock_db.refresh = AsyncMock()
        
        service = OrderService(mock_db)
        
        with patch('backend.services.order_service.get_async_session') as mock_get_session:
            mock_session = MagicMock()
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
            
            with patch('backend.services.order_service.SegmentationService') as mock_seg_service:
                with patch('backend.services.order_service.task_manager') as mock_task_manager:
                    mock_task_manager.submit = AsyncMock()
                    
                    result = await service.record_order(
                        business_id=UUID("12345678-1234-1234-1234-123456789def"),
                        customer_id=UUID("12345678-1234-1234-1234-123456789ghi"),
                        amount=1000.0,
                        discount_amount=100.0,
                        metadata={"note": "test"}
                    )
                    
                    assert result is not None

    @pytest.mark.asyncio
    async def test_record_order_customer_not_found(self):
        """Test order recording when customer not found."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        
        # Mock the database query returning None
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute = AsyncMock(return_value=mock_result)
        mock_db.begin = MagicMock(return_value=MagicMock(__aenter__=AsyncMock(), __aexit__=AsyncMock()))
        
        service = OrderService(mock_db)
        
        with patch('backend.services.order_service.logger') as mock_logger:
            result = await service.record_order(
                business_id=UUID("12345678-1234-1234-1234-123456789def"),
                customer_id=UUID("12345678-1234-1234-1234-123456789ghi"),
                amount=1000.0
            )
            
            assert result is None
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_record_order_exception(self):
        """Test order recording with exception."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        mock_db.begin = MagicMock(side_effect=Exception("DB error"))
        mock_db.rollback = AsyncMock()
        
        service = OrderService(mock_db)
        
        with patch('backend.services.order_service.logger') as mock_logger:
            result = await service.record_order(
                business_id=UUID("12345678-1234-1234-1234-123456789def"),
                customer_id=UUID("12345678-1234-1234-1234-123456789ghi"),
                amount=1000.0
            )
            
            assert result is None
            mock_logger.error.assert_called_once()


class TestGetCustomerOrders:
    """Tests for get_customer_orders method."""

    @pytest.mark.asyncio
    async def test_get_customer_orders(self):
        """Test retrieving customer orders."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        mock_order1 = MagicMock()
        mock_order2 = MagicMock()
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_order1, mock_order2]
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        service = OrderService(mock_db)
        
        customer_id = UUID("12345678-1234-1234-1234-123456789abc")
        result = await service.get_customer_orders(customer_id, limit=10, offset=0)
        
        assert len(result) == 2
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_customer_orders_empty(self):
        """Test retrieving orders when none exist."""
        from backend.services.order_service import OrderService
        
        mock_db = MagicMock()
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        service = OrderService(mock_db)
        
        customer_id = UUID("12345678-1234-1234-1234-123456789abc")
        result = await service.get_customer_orders(customer_id)
        
        assert len(result) == 0


class TestGetOrderService:
    """Tests for get_order_service function."""

    @pytest.mark.asyncio
    async def test_get_order_service(self):
        """Test get_order_service dependency."""
        from backend.services.order_service import get_order_service
        
        mock_db = MagicMock()
        
        with patch('backend.services.order_service.get_async_session') as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_db)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
            
            # Get the async generator
            gen = get_order_service()
            service = await gen.__anext__()
            
            assert service.db == mock_db

    @pytest.mark.asyncio
    async def test_get_order_service_no_db(self):
        """Test get_order_service when db is None."""
        from backend.services.order_service import get_order_service
        
        with patch('backend.services.order_service.get_async_session') as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
            
            with pytest.raises(Exception) as exc_info:
                gen = get_order_service()
                await gen.__anext__()
            
            assert "Database session unavailable" in str(exc_info.value)


# ============================================================================
# WhatsApp Service Tests
# ============================================================================

class TestWhatsAppServiceInit:
    """Tests for WhatsAppService initialization."""

    def test_initialization_with_credentials(self):
        """Test WhatsAppService initialization with credentials."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = "test_key"
            mock_settings.return_value.whatsapp_phone_number_id = "12345"
            mock_settings.return_value.app_env = "development"
            
            service = WhatsAppService()
            
            assert service.api_key == "test_key"
            assert service.phone_number_id == "12345"
            assert service.enabled is True

    def test_initialization_no_credentials(self):
        """Test WhatsAppService initialization without credentials."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = ""
            mock_settings.return_value.whatsapp_phone_number_id = ""
            mock_settings.return_value.app_env = "development"
            
            service = WhatsAppService()
            
            assert service.enabled is False

    def test_initialization_production_error(self):
        """Test WhatsAppService raises error in production without credentials."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = ""
            mock_settings.return_value.whatsapp_phone_number_id = ""
            mock_settings.return_value.app_env = "production"
            
            with pytest.raises(ValueError) as exc_info:
                WhatsAppService()
            
            assert "credentials missing" in str(exc_info.value)


class TestSendTemplateMessage:
    """Tests for send_template_message method."""

    @pytest.mark.asyncio
    async def test_send_template_message(self):
        """Test sending template message."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = "test_key"
            mock_settings.return_value.whatsapp_phone_number_id = "12345"
            mock_settings.return_value.app_env = "development"
            
            service = WhatsAppService()
            
            with patch('backend.services.whatsapp_service.logger') as mock_logger:
                with patch('asyncio.sleep', new_callable=AsyncMock):
                    result = await service.send_template_message(
                        to_phone="+911234567890",
                        template_name="campaign_notification",
                        language_code="en",
                        components=[{"type": "body", "parameters": [{"type": "text", "text": "Diwali"}]}]
                    )
                    
                    assert result["status"] == "sent"
                    assert "message_id" in result
                    assert result["recipient"] == "+911234567890"
                    mock_logger.info.assert_called_once()


class TestSendCampaignBroadcast:
    """Tests for send_campaign_broadcast method."""

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast(self):
        """Test sending campaign broadcast."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = "test_key"
            mock_settings.return_value.whatsapp_phone_number_id = "12345"
            mock_settings.return_value.app_env = "development"
            
            service = WhatsAppService()
            
            with patch('backend.services.whatsapp_service.logger') as mock_logger:
                recipients = ["+911234567890", "+911234567891", "+911234567892"]
                
                result = await service.send_campaign_broadcast(
                    recipients=recipients,
                    message_text="Check out our Diwali sale!",
                    city="Mumbai"
                )
                
                assert result["total_sent"] == 3
                assert "broadcast_id" in result
                assert result["city_context"] == "Mumbai"
                assert len(result["results"]) == 3
                mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast_empty_list(self):
        """Test sending broadcast with empty recipient list."""
        from backend.services.whatsapp_service import WhatsAppService
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = "test_key"
            mock_settings.return_value.whatsapp_phone_number_id = "12345"
            mock_settings.return_value.app_env = "development"
            
            service = WhatsAppService()
            
            result = await service.send_campaign_broadcast(
                recipients=[],
                message_text="Test message",
                city="Delhi"
            )
            
            assert result["total_sent"] == 0
            assert result["delivered"] == 0


class TestGetWhatsAppService:
    """Tests for get_whatsapp_service function."""

    def test_get_whatsapp_service_singleton(self):
        """Test get_whatsapp_service returns singleton."""
        from backend.services.whatsapp_service import get_whatsapp_service
        
        with patch('backend.services.whatsapp_service._whatsapp_service', None):
            with patch('backend.services.whatsapp_service.WhatsAppService') as mock_service_class:
                mock_instance = MagicMock()
                mock_service_class.return_value = mock_instance
                
                service1 = get_whatsapp_service()
                service2 = get_whatsapp_service()
                
                # Should create only once
                mock_service_class.assert_called_once()
                assert service1 is service2 is mock_instance

    def test_get_whatsapp_service_existing(self):
        """Test get_whatsapp_service returns existing instance."""
        from backend.services.whatsapp_service import get_whatsapp_service
        
        mock_existing = MagicMock()
        
        with patch('backend.services.whatsapp_service._whatsapp_service', mock_existing):
            result = get_whatsapp_service()
            
            assert result == mock_existing


# ============================================================================
# Integration Tests
# ============================================================================

class TestOrderWhatsAppIntegration:
    """Integration tests for Order and WhatsApp services."""

    @pytest.mark.asyncio
    async def test_order_triggers_notification(self):
        """Test that order recording could trigger WhatsApp notification."""
        from backend.services.order_service import OrderService
        from backend.services.whatsapp_service import WhatsAppService
        
        # This is a conceptual test showing how services could integrate
        mock_db = MagicMock()
        order_service = OrderService(mock_db)
        
        # Verify both services exist and have expected methods
        assert hasattr(order_service, 'record_order')
        
        with patch('backend.services.whatsapp_service.get_settings') as mock_settings:
            mock_settings.return_value.whatsapp_api_key = "test_key"
            mock_settings.return_value.whatsapp_phone_number_id = "12345"
            mock_settings.return_value.app_env = "development"
            
            whatsapp_service = WhatsAppService()
            assert hasattr(whatsapp_service, 'send_template_message')
