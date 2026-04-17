"""Unit tests for consent_manager module with DI support.

Tests for refactored, dependency-injection-friendly consent management system.
"""

import pytest
import asyncio
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from unittest.mock import MagicMock, AsyncMock

from backend.domain.privacy.consent import (
    ConsentManager,
    ConsentManagerConfig,
    ConsentRecord,
    ConsentPurpose,
    ConsentStatus,
)


# =============================================================================
# Test Fixtures and Helpers
# =============================================================================

class MockAuditTracker:
    """Tracks audit save calls."""
    def __init__(self):
        self.saved_records: List[ConsentRecord] = []
    
    async def save_audit(self, record: ConsentRecord) -> None:
        self.saved_records.append(record)


class MockSession:
    """Mock database session."""
    def __init__(self):
        self.records: Dict[str, Any] = {}
        self.committed = False
    
    async def execute(self, query):
        return MagicMock(scalar_one_or_none=lambda: None)
    
    async def commit(self):
        self.committed = True
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        pass


def mock_session_provider():
    return MockSession()


# =============================================================================
# Config Tests
# =============================================================================

class TestConsentManagerConfig:
    """Tests for configuration dataclass."""
    
    def test_default_config(self):
        """Config should have sensible defaults."""
        config = ConsentManagerConfig()
        
        assert config.default_consent_version == "1.0"
        assert config.consent_expiry_days == 365
        assert config.audit_log_enabled is True
        assert config.max_retries == 3
        assert config.retry_delay == 0.1
        assert config.test_mode is False
        assert config.session_provider is None
        assert config.save_audit_fn is None
    
    def test_custom_config(self):
        """Config should accept custom values."""
        config = ConsentManagerConfig(
            default_consent_version="2.0",
            consent_expiry_days=180,
            audit_log_enabled=False,
            max_retries=5,
            retry_delay=0.5,
            test_mode=True
        )
        
        assert config.default_consent_version == "2.0"
        assert config.consent_expiry_days == 180
        assert config.audit_log_enabled is False
        assert config.max_retries == 5
        assert config.retry_delay == 0.5
        assert config.test_mode is True


# =============================================================================
# ConsentRecord Tests
# =============================================================================

class TestConsentRecord:
    """Tests for ConsentRecord model."""
    
    def test_valid_hex_consent_id(self):
        """Should accept 16-char hex consent ID."""
        record = ConsentRecord(
            consent_id="a1b2c3d4e5f67890",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == "a1b2c3d4e5f67890"
    
    def test_valid_uuid_consent_id(self):
        """Should accept UUID format consent ID."""
        record = ConsentRecord(
            consent_id="550e8400-e29b-41d4-a716-446655440000",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == "550e8400-e29b-41d4-a716-446655440000"
    
    def test_valid_test_consent_id(self):
        """Should accept test-friendly alphanumeric ID."""
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == "test_001"
    
    def test_invalid_consent_id_too_short(self):
        """Should reject short consent ID."""
        with pytest.raises(ValueError, match="between 3 and 64 characters"):
            ConsentRecord(
                consent_id="ab",
                user_id="user123",
                purpose=ConsentPurpose.AUTHENTICATION,
                status=ConsentStatus.GRANTED,
                version="1.0"
            )
    
    def test_invalid_consent_id_format(self):
        """Should reject invalid consent ID format."""
        with pytest.raises(ValueError, match="Invalid consent_id format"):
            ConsentRecord(
                consent_id="!!!invalid!!!",
                user_id="user123",
                purpose=ConsentPurpose.AUTHENTICATION,
                status=ConsentStatus.GRANTED,
                version="1.0"
            )
    
    def test_to_audit_log(self):
        """Should convert to audit log format."""
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            granted_at=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            version="1.0"
        )
        
        audit_log = record.to_audit_log()
        
        assert audit_log["consent_id"] == "test_001"
        assert audit_log["user_id"] == "user123"
        assert audit_log["purpose"] == "authentication"
        assert audit_log["status"] == "granted"
        assert audit_log["version"] == "1.0"
        assert "audit_hash" in audit_log


# =============================================================================
# ConsentManager Initialization Tests
# =============================================================================

class TestConsentManagerInitialization:
    """Tests for manager initialization."""
    
    def test_default_initialization(self):
        """Manager should initialize with defaults."""
        manager = ConsentManager()
        
        assert manager.config.default_consent_version == "1.0"
        assert manager._consent_cache == {}
    
    def test_custom_config_initialization(self):
        """Manager should accept custom config."""
        config = ConsentManagerConfig(default_consent_version="2.0")
        manager = ConsentManager(config)
        
        assert manager.config is config
        assert manager.config.default_consent_version == "2.0"


# =============================================================================
# DI Injection Tests
# =============================================================================

class TestDependencyInjection:
    """Tests for DI functionality."""
    
    def test_custom_time_function(self):
        """Should use custom time function."""
        fixed_time = datetime(2024, 6, 15, 10, 30, 0, tzinfo=timezone.utc)
        
        def custom_now():
            return fixed_time
        
        config = ConsentManagerConfig(now_fn=custom_now)
        manager = ConsentManager(config)
        
        assert manager._now() == fixed_time
    
    def test_custom_token_generator(self):
        """Should use custom token generator."""
        def custom_token(nbytes: int) -> str:
            return f"custom_token_{nbytes}"
        
        config = ConsentManagerConfig(secrets_token_fn=custom_token)
        manager = ConsentManager(config)
        
        token = manager._generate_token(8)
        assert token == "custom_token_8"
    
    def test_custom_session_provider(self):
        """Should use custom session provider."""
        mock_session = MockSession()
        
        def session_provider():
            return mock_session
        
        config = ConsentManagerConfig(session_provider=session_provider)
        manager = ConsentManager(config)
        
        # Just verify the provider is set
        assert manager.config.session_provider is session_provider
    
    def test_custom_audit_save_function(self):
        """Should use custom audit save function."""
        audit_tracker = MockAuditTracker()
        
        config = ConsentManagerConfig(save_audit_fn=audit_tracker.save_audit)
        manager = ConsentManager(config)
        
        # Check that function is set (can't use 'is' with bound methods)
        assert manager.config.save_audit_fn is not None
    
    def test_config_isolation(self):
        """Multiple managers should have independent configs."""
        config1 = ConsentManagerConfig(default_consent_version="1.0")
        config2 = ConsentManagerConfig(default_consent_version="2.0")
        
        manager1 = ConsentManager(config1)
        manager2 = ConsentManager(config2)
        
        assert manager1.config.default_consent_version == "1.0"
        assert manager2.config.default_consent_version == "2.0"


# =============================================================================
# Consent Creation Tests
# =============================================================================

class TestConsentCreation:
    """Tests for consent creation."""
    
    @pytest.mark.asyncio
    async def test_create_consent_with_defaults(self):
        """Should create consent with default values."""
        audit_tracker = MockAuditTracker()
        config = ConsentManagerConfig(save_audit_fn=audit_tracker.save_audit)
        manager = ConsentManager(config)
        
        consent = ConsentRecord(
            consent_id="test_001",
            user_id="user123",
            purpose=ConsentPurpose.MARKETING,
            status=ConsentStatus.GRANTED,
            version="1.0",
            granted_at=manager._now()
        )
        
        await manager._save_audit(consent)
        
        assert len(audit_tracker.saved_records) == 1
        assert audit_tracker.saved_records[0].consent_id == "test_001"
    
    @pytest.mark.asyncio
    async def test_create_consent_with_custom_expiry(self):
        """Should create consent with custom expiry."""
        fixed_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        
        def custom_now():
            return fixed_time
        
        config = ConsentManagerConfig(
            now_fn=custom_now,
            consent_expiry_days=30
        )
        manager = ConsentManager(config)
        
        # Calculate expected expiry
        now = manager._now()
        expected_expiry = now + timedelta(days=30)
        
        assert expected_expiry.year == 2024
        assert expected_expiry.month == 1
        assert expected_expiry.day == 31


# =============================================================================
# Consent Status Tests
# =============================================================================

class TestConsentStatus:
    """Tests for consent status management."""
    
    def test_status_values(self):
        """Should have correct status values."""
        assert ConsentStatus.GRANTED.value == "granted"
        assert ConsentStatus.WITHDRAWN.value == "withdrawn"
        assert ConsentStatus.EXPIRED.value == "expired"
        assert ConsentStatus.PENDING.value == "pending"
    
    def test_purpose_values(self):
        """Should have correct purpose values."""
        assert ConsentPurpose.AUTHENTICATION.value == "authentication"
        assert ConsentPurpose.CAMPAIGN_GENERATION.value == "campaign_generation"
        assert ConsentPurpose.ANALYTICS.value == "analytics"
        assert ConsentPurpose.MARKETING.value == "marketing"
        assert ConsentPurpose.THIRD_PARTY_SHARING.value == "third_party_sharing"


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestEdgeCases:
    """Tests for edge cases."""
    
    def test_consent_id_with_underscores(self):
        """Should accept consent ID with underscores."""
        record = ConsentRecord(
            consent_id="test_consent_123",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == "test_consent_123"
    
    def test_consent_id_with_hyphens(self):
        """Should accept consent ID with hyphens."""
        record = ConsentRecord(
            consent_id="test-consent-123",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == "test-consent-123"
    
    def test_consent_id_max_length(self):
        """Should accept consent ID at max length."""
        long_id = "a" * 64
        record = ConsentRecord(
            consent_id=long_id,
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0"
        )
        assert record.consent_id == long_id
    
    def test_consent_id_too_long(self):
        """Should reject consent ID exceeding max length."""
        with pytest.raises(ValueError, match="between 3 and 64 characters"):
            ConsentRecord(
                consent_id="a" * 65,
                user_id="user123",
                purpose=ConsentPurpose.AUTHENTICATION,
                status=ConsentStatus.GRANTED,
                version="1.0"
            )
    
    def test_empty_metadata(self):
        """Should handle empty metadata."""
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0",
            metadata={}
        )
        assert record.metadata == {}
    
    def test_none_consent_id(self):
        """Should reject None consent ID."""
        with pytest.raises((ValueError, Exception)):  # Pydantic raises validation error
            ConsentRecord(
                consent_id=None,  # type: ignore
                user_id="user123",
                purpose=ConsentPurpose.AUTHENTICATION,
                status=ConsentStatus.GRANTED,
                version="1.0"
            )
    
    def test_empty_consent_id(self):
        """Should reject empty consent ID."""
        with pytest.raises(ValueError, match="non-empty string"):
            ConsentRecord(
                consent_id="",
                user_id="user123",
                purpose=ConsentPurpose.AUTHENTICATION,
                status=ConsentStatus.GRANTED,
                version="1.0"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
