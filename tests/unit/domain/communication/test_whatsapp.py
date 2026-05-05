"""
Unit Tests: WhatsApp Service - WhatsApp message simulation

Tests for WhatsAppService with mocked settings.

BEHAVIORS COVERED:
- whatsapp/send_template_message
- whatsapp/send_campaign_broadcast
- whatsapp/singleton_instance
- whatsapp/production_credentials_check
"""

import pytest
from unittest import mock


class TestWhatsAppServiceUnit:
    """Unit tests for WhatsAppService."""

    @pytest.fixture
    def mock_settings_dev(self):
        """Mock development settings (no credentials required)."""
        settings = mock.MagicMock()
        settings.app_env = "development"
        settings.whatsapp_api_key = None
        settings.whatsapp_phone_number_id = None
        return settings

    @pytest.fixture
    def mock_settings_prod_valid(self):
        """Mock production settings with valid credentials."""
        settings = mock.MagicMock()
        settings.app_env = "production"
        settings.whatsapp_api_key = "test_api_key"
        settings.whatsapp_phone_number_id = "test_phone_id"
        return settings

    @pytest.fixture
    def service_dev(self, mock_settings_dev):
        """Create WhatsAppService in development mode."""
        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=mock_settings_dev,
        ):
            from backend.domain.communication.whatsapp import WhatsAppService
            svc = WhatsAppService()
            yield svc

    @pytest.fixture
    def service_prod(self, mock_settings_prod_valid):
        """Create WhatsAppService in production mode."""
        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=mock_settings_prod_valid,
        ):
            from backend.domain.communication.whatsapp import WhatsAppService
            svc = WhatsAppService()
            yield svc

    # ==========================================================================
    # INITIALIZATION TESTS
    # ==========================================================================

    def test_service_dev_mode_no_credentials(self, mock_settings_dev):
        """
        BEHAVIOR_ID: COMM_015
        BEHAVIOR: BEHAVIOR_ID: COMM_009
        """
        mock_settings_dev.app_env = "development"
        mock_settings_dev.whatsapp_api_key = None
        mock_settings_dev.whatsapp_phone_number_id = None

        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=mock_settings_dev,
        ):
            from backend.domain.communication.whatsapp import WhatsAppService
            service = WhatsAppService()

            assert service.enabled is False

    def test_service_prod_mode_with_credentials(self, mock_settings_prod_valid):
        """
        BEHAVIOR_ID: COMM_016
        BEHAVIOR: BEHAVIOR_ID: COMM_010
        """
        mock_settings_prod_valid.app_env = "production"
        mock_settings_prod_valid.whatsapp_api_key = "valid_key"
        mock_settings_prod_valid.whatsapp_phone_number_id = "valid_phone_id"

        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=mock_settings_prod_valid,
        ):
            from backend.domain.communication.whatsapp import WhatsAppService
            service = WhatsAppService()

            assert service.enabled is True
            assert service.api_key == "valid_key"
            assert service.phone_number_id == "valid_phone_id"

    def test_service_prod_mode_missing_credentials(self):
        """
        BEHAVIOR_ID: COMM_017
        BEHAVIOR: BEHAVIOR_ID: COMM_011
        """
        settings = mock.MagicMock()
        settings.app_env = "production"
        settings.whatsapp_api_key = None
        settings.whatsapp_phone_number_id = None

        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=settings,
        ):
            from backend.domain.communication.whatsapp import WhatsAppService
            with pytest.raises(ValueError, match="WhatsApp API credentials missing") as exc_info:
                WhatsAppService()
            assert "credentials missing" in str(exc_info.value).lower()

    # ==========================================================================
    # SEND TEMPLATE MESSAGE TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_send_template_message_success(self, service_dev):
        """
        BEHAVIOR_ID: WHATSAPP_004
        BEHAVIOR: Send template message returns success response.
        """
        components = [
            {"type": "header", "parameters": [{"type": "text", "text": "Diwali"}]},
            {"type": "body", "parameters": [{"type": "text", "text": "50% off"}]},
        ]

        result = await service_dev.send_template_message(
            to_phone="+919876543210",
            template_name="festival_promo",
            language_code="hi",
            components=components,
        )

        assert result["status"] == "sent"
        assert "message_id" in result
        assert result["recipient"] == "+919876543210"
        assert "timestamp" in result

    @pytest.mark.asyncio
    async def test_send_template_message_different_languages(self, service_dev):
        """Send template with different language codes."""
        for lang in ["hi", "en", "mr", "ta"]:
            result = await service_dev.send_template_message(
                to_phone="+919876543210",
                template_name="promo",
                language_code=lang,
                components=[],
            )

            assert result["status"] == "sent"

    # ==========================================================================
    # SEND CAMPAIGN BROADCAST TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast_success(self, service_dev):
        """Broadcast to multiple recipients."""
        recipients = ["+919876543210", "+919876543211", "+919876543212"]
        message = "Special Diwali offer! 50% off on all items!"

        result = await service_dev.send_campaign_broadcast(
            recipients=recipients,
            message_text=message,
            city="delhi",
        )

        assert result["total_sent"] == 3
        assert result["city_context"] == "delhi"
        assert "broadcast_id" in result
        assert "results" in result
        assert len(result["results"]) == 3

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast_empty_recipients(self, service_dev):
        """Broadcast with empty recipients list."""
        result = await service_dev.send_campaign_broadcast(
            recipients=[],
            message_text="Test message",
            city="mumbai",
        )

        assert result["total_sent"] == 0
        assert result["delivered"] == 0
        assert result["city_context"] == "mumbai"

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast_large_list(self, service_dev):
        """Broadcast to large recipient list."""
        recipients = [f"+919876543{i:03d}" for i in range(100)]

        result = await service_dev.send_campaign_broadcast(
            recipients=recipients,
            message_text="Big promotion!",
            city="bangalore",
        )

        assert result["total_sent"] == 100
        assert result["city_context"] == "bangalore"

    @pytest.mark.asyncio
    async def test_send_campaign_broadcast_delivery_stats(self, service_dev):
        """Broadcast returns delivery statistics."""
        recipients = ["+919876543210"] * 10

        result = await service_dev.send_campaign_broadcast(
            recipients=recipients,
            message_text="Test",
            city="chennai",
        )

        assert result["total_sent"] == 10
        # Should have delivered count between 0-10 (random simulation)
        assert 0 <= result["delivered"] <= 10
        assert len(result["results"]) == 10

    # ==========================================================================
    # SINGLETON TESTS
    # ==========================================================================

    def test_get_whatsapp_service_singleton(self, mock_settings_dev):
        """
        BEHAVIOR_ID: COMM_018
        BEHAVIOR: BEHAVIOR_ID: COMM_012
        """
        with mock.patch(
            "backend.domain.communication.whatsapp.get_settings",
            return_value=mock_settings_dev,
        ):
            from backend.domain.communication.whatsapp import (
                get_whatsapp_service,
                _whatsapp_service,
                WhatsAppService,
            )

            # Reset singleton for test
            import backend.domain.communication.whatsapp as wa_module
            wa_module._whatsapp_service = None

            service1 = get_whatsapp_service()
            service2 = get_whatsapp_service()

            assert service1 is service2
            assert isinstance(service1, WhatsAppService)
