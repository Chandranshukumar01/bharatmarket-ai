"""Comprehensive tests for gemini_service.py and email_service.py - Phase 6+ coverage uplift.

Targets:
- gemini_service.py (243 lines, 0% -> 60%+)
- email_service.py (149 lines, 0% -> 70%+)
"""

import pytest
from unittest.mock import MagicMock, patch, ANY, AsyncMock
import asyncio


# ============================================================================
# Gemini Service Tests
# ============================================================================

class TestGeminiServiceInit:
    """Tests for GeminiService initialization."""

    def test_initialization_with_defaults(self):
        """Test GeminiService initialization with defaults."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService()
        
        assert service.api_key is None
        assert service.model_name == "gemini-1.5-flash"
        assert service._model is None
        assert service._genai is None

    def test_initialization_with_params(self):
        """Test GeminiService initialization with parameters."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService(api_key="test_key", model="gemini-2.5-pro")
        
        assert service.api_key == "test_key"
        assert service.model_name == "gemini-2.5-pro"


class TestGetGenai:
    """Tests for _get_genai method."""

    def test_get_genai_lazy_load(self):
        """Test lazy loading of genai module."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService(api_key="test_key")
        
        with patch('google.generativeai') as mock_genai:
            result = service._get_genai()
            
            assert result == mock_genai
            mock_genai.configure.assert_called_once_with(api_key="test_key")

    def test_get_genai_caches_result(self):
        """Test that genai module is cached after first load."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService()
        
        with patch('google.generativeai') as mock_genai:
            # First call
            result1 = service._get_genai()
            # Second call - should use cached value
            result2 = service._get_genai()
            
            assert result1 == result2 == mock_genai
            # Configure should only be called once
            mock_genai.configure.assert_called_once()


class TestGetModel:
    """Tests for _get_model method."""

    def test_get_model_lazy_load(self):
        """Test lazy loading of model."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService(model="gemini-2.5-pro")
        
        with patch('google.generativeai') as mock_genai:
            mock_model_class = MagicMock()
            mock_genai.GenerativeModel = mock_model_class
            
            result = service._get_model()
            
            mock_model_class.assert_called_once_with("gemini-2.5-pro")
            assert result == mock_model_class.return_value

    def test_get_model_caches_result(self):
        """Test that model is cached after first load."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService()
        
        with patch('google.generativeai') as mock_genai:
            mock_model_class = MagicMock()
            mock_genai.GenerativeModel = mock_model_class
            
            # First call
            result1 = service._get_model()
            # Second call - should use cached value
            result2 = service._get_model()
            
            assert result1 == result2
            # GenerativeModel should only be called once
            mock_model_class.assert_called_once()


class TestGenerateContent:
    """Tests for generate_content method."""

    @pytest.mark.asyncio
    async def test_generate_content_success(self):
        """Test successful content generation."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService(api_key="test_key")
        
        # Mock the model
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Generated content"
        mock_model.generate_content.return_value = mock_response
        
        service._model = mock_model
        
        with patch('backend.services.gemini_service.trace') as mock_trace:
            mock_tracer = MagicMock()
            mock_trace.get_tracer.return_value = mock_tracer
            mock_span = MagicMock()
            mock_tracer.start_as_current_span.return_value.__enter__ = MagicMock(return_value=mock_span)
            mock_tracer.start_as_current_span.return_value.__exit__ = MagicMock(return_value=None)
            
            with patch('asyncio.to_thread', return_value=mock_response):
                result = await service.generate_content("Test prompt")
                
                assert result["text"] == "Generated content"
                assert "metadata" in result

    @pytest.mark.asyncio
    async def test_generate_content_with_params(self):
        """Test content generation with custom parameters."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService()
        
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Generated"
        mock_model.generate_content.return_value = mock_response
        service._model = mock_model
        
        with patch('backend.services.gemini_service.trace') as mock_trace:
            mock_tracer = MagicMock()
            mock_trace.get_tracer.return_value = mock_tracer
            mock_span = MagicMock()
            mock_tracer.start_as_current_span.return_value.__enter__ = MagicMock(return_value=mock_span)
            mock_tracer.start_as_current_span.return_value.__exit__ = MagicMock(return_value=None)
            
            with patch('asyncio.to_thread', return_value=mock_response):
                result = await service.generate_content(
                    "Test prompt",
                    temperature=0.7,
                    max_tokens=1000
                )
                
                assert result["text"] == "Generated"


# ============================================================================
# Email Service Tests
# ============================================================================

class TestEmailServiceInit:
    """Tests for EmailService initialization."""

    def test_initialization(self):
        """Test EmailService initialization."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = True
            mock_settings.return_value.resend_api_key = "test_key"
            
            service = EmailService()
            
            assert service.enabled is True
            assert service.api_key == "test_key"
            assert service.from_email == "noreply@bharatmarket.ai"

    def test_initialization_disabled(self):
        """Test EmailService when disabled."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = False
            mock_settings.return_value.resend_api_key = ""
            
            service = EmailService()
            
            assert service.enabled is False
            assert service.api_key == ""


class TestSendCampaignGenerated:
    """Tests for send_campaign_generated method."""

    @pytest.mark.asyncio
    async def test_send_disabled(self):
        """Test sending when email is disabled."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = False
            mock_settings.return_value.resend_api_key = ""
            
            service = EmailService()
            
            with patch('backend.services.email_service.logger') as mock_logger:
                result = await service.send_campaign_generated(
                    "test@example.com",
                    "Test User",
                    {"city": "Mumbai", "festival": "Diwali", "business_type": "Retail"}
                )
                
                assert result is False
                mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_no_api_key(self):
        """Test sending when no API key."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = True
            mock_settings.return_value.resend_api_key = ""
            
            service = EmailService()
            
            result = await service.send_campaign_generated(
                "test@example.com",
                "Test User",
                {"city": "Mumbai", "festival": "Diwali", "business_type": "Retail"}
            )
            
            assert result is False

    @pytest.mark.asyncio
    async def test_send_budget_limit_reached(self):
        """Test sending when budget limit reached."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = True
            mock_settings.return_value.resend_api_key = "test_key"
            
            service = EmailService()
            
            with patch('backend.services.email_service.get_budget_manager') as mock_budget:
                mock_budget_manager = MagicMock()
                mock_budget_manager.check_and_increment.return_value = False
                mock_budget.return_value = mock_budget_manager
                
                with patch('backend.services.email_service.logger') as mock_logger:
                    result = await service.send_campaign_generated(
                        "test@example.com",
                        "Test User",
                        {"city": "Mumbai", "festival": "Diwali", "business_type": "Retail"}
                    )
                    
                    assert result is False
                    mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_resend_not_installed(self):
        """Test sending when resend package not installed."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = True
            mock_settings.return_value.resend_api_key = "test_key"
            
            service = EmailService()
            
            with patch('backend.services.email_service.get_budget_manager') as mock_budget:
                mock_budget_manager = MagicMock()
                mock_budget_manager.check_and_increment.return_value = True
                mock_budget.return_value = mock_budget_manager
                
                with patch('backend.services.email_service.resend', None):
                    with patch('backend.services.email_service.logger') as mock_logger:
                        result = await service.send_campaign_generated(
                            "test@example.com",
                            "Test User",
                            {"city": "Mumbai", "festival": "Diwali", "business_type": "Retail"}
                        )
                        
                        assert result is False
                        mock_logger.error.assert_called_once()


class TestSendWeeklyReport:
    """Tests for send_weekly_report method."""

    @pytest.mark.asyncio
    async def test_send_weekly_report_disabled(self):
        """Test sending weekly report when disabled."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = False
            mock_settings.return_value.resend_api_key = ""
            
            service = EmailService()
            
            result = await service.send_weekly_report(
                "test@example.com",
                "Test User",
                {"campaigns": 5, "impressions": 1000}
            )
            
            assert result is False

    @pytest.mark.asyncio
    async def test_send_weekly_report_resend_not_installed(self):
        """Test sending weekly report when resend not installed."""
        from backend.services.email_service import EmailService
        
        with patch('backend.services.email_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_email_notifications = True
            mock_settings.return_value.resend_api_key = "test_key"
            
            service = EmailService()
            
            with patch('backend.services.email_service.resend', None):
                with patch('backend.services.email_service.logger') as mock_logger:
                    result = await service.send_weekly_report(
                        "test@example.com",
                        "Test User",
                        {"campaigns": 5}
                    )
                    
                    assert result is False
                    mock_logger.error.assert_called_once()


# ============================================================================
# Integration Tests
# ============================================================================

class TestGeminiEmailIntegration:
    """Integration tests for Gemini and Email services."""

    @pytest.mark.asyncio
    async def test_gemini_service_full_workflow(self):
        """Test full Gemini service workflow."""
        from backend.services.gemini_service import GeminiService
        
        service = GeminiService(api_key="test_key", model="gemini-2.5-pro")
        
        with patch('google.generativeai') as mock_genai:
            mock_model = MagicMock()
            mock_response = MagicMock()
            mock_response.text = "Campaign content generated"
            mock_model.generate_content.return_value = mock_response
            mock_genai.GenerativeModel.return_value = mock_model
            
            with patch('backend.services.gemini_service.trace') as mock_trace:
                mock_tracer = MagicMock()
                mock_trace.get_tracer.return_value = mock_tracer
                mock_span = MagicMock()
                mock_tracer.start_as_current_span.return_value.__enter__ = MagicMock(return_value=mock_span)
                mock_tracer.start_as_current_span.return_value.__exit__ = MagicMock(return_value=None)
                
                with patch('asyncio.to_thread', return_value=mock_response):
                    result = await service.generate_content("Generate Diwali campaign for Mumbai")
                    
                    assert result["text"] == "Campaign content generated"
                    assert "metadata" in result
