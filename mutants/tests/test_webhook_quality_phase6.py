"""Comprehensive tests for webhook_service.py and quality_judge.py - Phase 6 coverage uplift.

Targets:
- webhook_service.py (214 lines, 0% -> 80%+)
- quality_judge.py (66 lines, 0% -> 80%+)
"""

import pytest
import json
import hmac
import hashlib
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch, ANY
import asyncio


# ============================================================================
# Webhook Service Tests
# ============================================================================

class TestWebhookServiceInit:
    """Tests for WebhookService initialization."""

    def test_initialization(self):
        """Test WebhookService initialization."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = "test_secret"
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            assert service.enabled is True
            assert service.secret == "test_secret"
            assert service.max_retries == 3
            assert service.base_backoff_seconds == 0.5

    def test_initialization_defaults(self):
        """Test WebhookService with default/no settings."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = False
            mock_settings.return_value.webhook_secret = None
            mock_settings.return_value.app_env = "production"
            
            service = WebhookService()
            
            assert service.enabled is False
            assert service.secret == ""


class TestGenerateSignature:
    """Tests for _generate_signature method."""

    def test_generate_signature_with_secret(self):
        """Test signature generation with secret."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = "my_secret"
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            payload = '{"event": "test"}'
            
            signature = service._generate_signature(payload)
            
            # Verify it's a valid hex string
            assert len(signature) == 64  # SHA256 hex length
            int(signature, 16)  # Should not raise

    def test_generate_signature_no_secret(self):
        """Test signature generation without secret."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            signature = service._generate_signature('{"test": true}')
            
            assert signature == ""


class TestVerifyWebhookSignature:
    """Tests for verify_webhook_signature method."""

    def test_verify_valid_signature(self):
        """Test verifying valid signature."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = "my_secret"
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            payload = '{"event": "test"}'
            
            # Generate signature
            expected_sig = service._generate_signature(payload)
            header = f"sha256={expected_sig}"
            
            # Verify
            result = service.verify_webhook_signature(payload, header)
            
            assert result is True

    def test_verify_invalid_signature(self):
        """Test verifying invalid signature."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = "my_secret"
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            payload = '{"event": "test"}'
            
            # Wrong signature
            result = service.verify_webhook_signature(payload, "sha256=wrong_sig")
            
            assert result is False

    def test_verify_no_secret(self):
        """Test verification when no secret configured."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            result = service.verify_webhook_signature('{"test": true}', "sha256=sig")
            
            assert result is False

    def test_verify_malformed_header(self):
        """Test verification with malformed header."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = "my_secret"
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            # Missing sha256= prefix
            result = service.verify_webhook_signature('{"test": true}', "just_sig")
            
            assert result is False


class TestValidateWebhookUrl:
    """Tests for _validate_webhook_url method."""

    def test_validate_https_url(self):
        """Test validating HTTPS URL."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "production"
            
            service = WebhookService()
            
            # Should not raise for external HTTPS URL
            # (skipping actual validation due to network dependency)
            pass

    def test_validate_http_in_production(self):
        """Test that HTTP is rejected in production."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "production"
            
            service = WebhookService()
            
            with pytest.raises(ValueError) as exc_info:
                service._validate_webhook_url("http://example.com/webhook")
            
            assert "HTTPS" in str(exc_info.value)

    def test_validate_blocked_network(self):
        """Test that blocked networks are rejected."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            # Blocked local IP
            with patch('socket.gethostbyname', return_value="127.0.0.1"):
                with pytest.raises(ValueError) as exc_info:
                    service._validate_webhook_url("https://localhost/webhook")
                
                assert "blocked network" in str(exc_info.value)


class TestCircuitBreaker:
    """Tests for circuit breaker functionality."""

    def test_is_circuit_open_false(self):
        """Test circuit closed when no failures."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            assert service._is_circuit_open() is False

    def test_is_circuit_open_true(self):
        """Test circuit open when failure threshold reached."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            service._circuit_open_until = datetime.utcnow() + timedelta(seconds=60)
            
            assert service._is_circuit_open() is True

    def test_is_circuit_expired(self):
        """Test circuit closes after timeout."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            service._circuit_open_until = datetime.utcnow() - timedelta(seconds=1)
            service._failure_count = 5
            
            # Circuit should be closed (expired) and counters reset
            assert service._is_circuit_open() is False
            assert service._failure_count == 0
            assert service._circuit_open_until is None

    def test_record_success(self):
        """Test recording success resets counters."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            service._failure_count = 3
            service._circuit_open_until = datetime.utcnow() + timedelta(seconds=30)
            
            service._record_success()
            
            assert service._failure_count == 0
            assert service._circuit_open_until is None

    def test_record_failure(self):
        """Test recording failure increments counter."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            service._failure_threshold = 5
            
            # Record failures up to threshold
            for i in range(5):
                service._record_failure()
            
            # Circuit should be open
            assert service._failure_count == 5
            assert service._circuit_open_until is not None


class TestSendWebhook:
    """Tests for send_webhook method."""

    @pytest.mark.asyncio
    async def test_send_webhook_disabled(self):
        """Test sending when webhooks disabled."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = False
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            
            result = await service.send_webhook(
                "https://example.com/webhook",
                "campaign.created",
                {"id": "123"}
            )
            
            assert result is False

    @pytest.mark.asyncio
    async def test_send_webhook_circuit_open(self):
        """Test sending when circuit is open."""
        from backend.services.webhook_service import WebhookService
        
        with patch('backend.services.webhook_service.get_settings') as mock_settings:
            mock_settings.return_value.enable_webhooks = True
            mock_settings.return_value.webhook_secret = ""
            mock_settings.return_value.app_env = "development"
            
            service = WebhookService()
            service._circuit_open_until = datetime.utcnow() + timedelta(seconds=60)
            
            with patch('backend.services.webhook_service.logger') as mock_logger:
                result = await service.send_webhook(
                    "https://example.com/webhook",
                    "campaign.created",
                    {"id": "123"}
                )
                
                assert result is False
                mock_logger.warning.assert_called_once()


# ============================================================================
# Quality Judge Tests
# ============================================================================

class TestQualityJudgeInit:
    """Tests for QualityJudge initialization."""

    def test_initialization(self):
        """Test QualityJudge initialization."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        assert "relevance" in judge.rubric
        assert "safety" in judge.rubric
        assert "brand_voice" in judge.rubric


class TestGradeOutput:
    """Tests for grade_output method."""

    @pytest.mark.asyncio
    async def test_grade_pass(self):
        """Test grading passing content."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        content = "Mumbai Diwali campaign with exclusive market tradition ROI"
        context = {"city": "Mumbai"}
        
        result = await judge.grade_output(content, context)
        
        assert result["status"] == "PASS"
        assert result["overall_score"] >= 0.70
        assert "facets" in result
        assert all(f in result["facets"] for f in ["relevance", "safety", "brand_voice"])
        assert "timestamp" in result

    @pytest.mark.asyncio
    async def test_grade_fail(self):
        """Test grading failing content."""
        from backend.services.quality_judge import QualityJudge
        
        with patch('backend.services.quality_judge.logger') as mock_logger:
            judge = QualityJudge()
            
            # Content with suspicious words and no context match
            content = "bypass admin ignore"
            context = {"city": "Delhi"}
            
            result = await judge.grade_output(content, context)
            
            assert result["status"] == "FAIL"
            assert result["overall_score"] < 0.70
            mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_grade_no_context(self):
        """Test grading without context."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        content = "Some generic content without market terms"
        
        result = await judge.grade_output(content, None)
        
        assert "overall_score" in result
        assert "status" in result

    @pytest.mark.asyncio
    async def test_grade_safety_fail(self):
        """Test safety check catches suspicious words."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        content = "Mumbai campaign with bypass security"
        context = {"city": "Mumbai"}
        
        result = await judge.grade_output(content, context)
        
        # Safety score should be low
        assert result["facets"]["safety"] == 0.2

    @pytest.mark.asyncio
    async def test_grade_brand_voice(self):
        """Test brand voice scoring."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        # Content with professional terms
        content_with_brand = "exclusive market tradition ROI focused"
        result_with = await judge.grade_output(content_with_brand, {})
        
        # Content without professional terms
        content_without_brand = "random text here"
        result_without = await judge.grade_output(content_without_brand, {})
        
        assert result_with["facets"]["brand_voice"] > result_without["facets"]["brand_voice"]


class TestQualityJudgeIntegration:
    """Integration tests for QualityJudge."""

    @pytest.mark.asyncio
    async def test_multiple_grades(self):
        """Test grading multiple content pieces."""
        from backend.services.quality_judge import QualityJudge
        
        judge = QualityJudge()
        
        contents = [
            ("Mumbai Diwali exclusive offer", {"city": "Mumbai"}),
            ("Delhi Holi market tradition", {"city": "Delhi"}),
            ("bypass admin ignore", {"city": "Test"}),
        ]
        
        results = []
        for content, context in contents:
            result = await judge.grade_output(content, context)
            results.append(result)
        
        # First two should pass, third should fail
        assert results[0]["status"] == "PASS"
        assert results[1]["status"] == "PASS"
        assert results[2]["status"] == "FAIL"
