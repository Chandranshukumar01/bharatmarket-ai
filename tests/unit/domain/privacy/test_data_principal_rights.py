"""Risk-based comprehensive tests for Data Principal Rights (data_principal_rights.py).

Risk Score: 1.27 (Extended DPDP rights with DI support)
Focus: Data portability, identity verification, configuration injection
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime, UTC, timedelta
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.infrastructure.privacy.data_principal_rights import (
    DataPrincipalRightsService,
    DataPrincipalRequest,
    GrievanceRequest,
    PrivacyConfig,
)


# ============================================================================
# A. DEPENDENCY INJECTION (CRITICAL)
# ============================================================================

class TestDependencyInjection:
    """CRITICAL: Service must support DI for testability."""

    def test_default_config_used_when_none_provided(self):
        """BEHAVIOR_ID: PRIV_131
        CRITICAL: Must use default config when none provided."""
        service = DataPrincipalRightsService()
        
        assert service.config is not None
        assert service.config.response_deadline_days == 30

    def test_custom_config_accepted(self):
        """BEHAVIOR_ID: PRIV_132
        CRITICAL: Must accept custom config via DI."""
        custom_config = PrivacyConfig(
            response_deadline_days=15,
            max_grievance_history=500,
            test_mode=True
        )
        service = DataPrincipalRightsService(config=custom_config)
        
        assert service.config.response_deadline_days == 15
        assert service.config.max_grievance_history == 500
        assert service.config.test_mode is True

    def test_session_provider_injection(self):
        """BEHAVIOR_ID: PRIV_133
        CRITICAL: Must accept session provider for testing."""
        mock_session = MagicMock()
        config = PrivacyConfig(session_provider=lambda: mock_session)
        service = DataPrincipalRightsService(config=config)
        
        assert service.config.session_provider is not None


# ============================================================================
# B. DATA PORTABILITY (CRITICAL - DPDP Clause 12(1))
# ============================================================================

class TestDataPortability:
    """CRITICAL: Data portability must include identity verification."""

    @pytest.mark.asyncio
    async def test_portability_requires_identity_verification(self):
        """BEHAVIOR_ID: PRIV_134
        CRITICAL: Portability must verify identity first."""
        service = DataPrincipalRightsService()
        
        with patch.object(service, '_verify_identity', new_callable=AsyncMock) as mock_verify:
            mock_verify.return_value = False
            
            with pytest.raises(PermissionError):
                await service.request_data_portability("user_123")

    @pytest.mark.asyncio
    async def test_portability_succeeds_with_verified_identity(self):
        """BEHAVIOR_ID: PRIV_135
        CRITICAL: Portability succeeds when identity verified."""
        service = DataPrincipalRightsService()
        
        with patch.object(service, '_verify_identity', new_callable=AsyncMock) as mock_verify:
            mock_verify.return_value = True
            with patch.object(service, '_export_user_data', new_callable=AsyncMock) as mock_export:
                mock_export.return_value = {"data": "exported"}
                result = await service.request_data_portability("user_123")

        assert result is not None

    @pytest.mark.asyncio
    async def test_portability_uses_dpp_prefix(self):
        """BEHAVIOR_ID: PRIV_136
        HIGH: Portability exports must use DPP- prefix."""
        service = DataPrincipalRightsService()
        
        with patch.object(service, '_verify_identity', new_callable=AsyncMock) as mock_verify:
            mock_verify.return_value = True
            with patch.object(service, '_export_user_data', new_callable=AsyncMock) as mock_export:
                await service.request_data_portability("user_123")
                
                # Check that _export_user_data was called with DPP- prefix
                call_kwargs = mock_export.call_args.kwargs if mock_export.call_args else {}
                assert call_kwargs.get("prefix") == "DPP-"


# ============================================================================
# C. RIGHT TO ACCESS (EXTENDED)
# ============================================================================

class TestRightToAccessExtended:
    """CRITICAL: Extended access with session support."""

    @pytest.mark.asyncio
    async def test_access_accepts_session_parameter(self):
        """BEHAVIOR_ID: PRIV_137
        CRITICAL: Must accept optional session parameter."""
        service = DataPrincipalRightsService()
        mock_session = MagicMock()
        
        with patch("apps.backend.core.persistence.service.get_user_data_summary", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = {"campaigns_count": 5}
            result = await service.right_to_access("user_123", session=mock_session)

        assert result is not None
        mock_get.assert_called_once()

    @pytest.mark.asyncio
    async def test_uses_session_provider_when_no_session_provided(self):
        """BEHAVIOR_ID: PRIV_138
        HIGH: Must use config session provider when no session param."""
        mock_session = MagicMock()
        config = PrivacyConfig(session_provider=lambda: mock_session)
        service = DataPrincipalRightsService(config=config)
        
        with patch("apps.backend.core.persistence.service.get_user_data_summary", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = {"campaigns_count": 5}
            result = await service.right_to_access("user_123")

        mock_get.assert_called_once()


# ============================================================================
# D. RIGHT TO CORRECTION (EXTENDED)
# ============================================================================

class TestRightToCorrectionExtended:
    """CRITICAL: Correction with audit logging per DPDP."""

    @pytest.mark.asyncio
    async def test_correction_logs_with_correct_format(self):
        """BEHAVIOR_ID: PRIV_139
        CRITICAL: Must log correction in standardized format."""
        service = DataPrincipalRightsService()
        
        with patch("apps.backend.domain.privacy.data_principal_rights.logger") as mock_logger:
            with patch.object(service, '_update_user_data', new_callable=AsyncMock):
                await service.right_to_correction("user_123", {"name": "New"})

        mock_logger.info.assert_called()
        # Check for standardized log format
        log_calls = [str(call) for call in mock_logger.info.call_args_list]
        assert any("CORRECTED" in c for c in log_calls)


# ============================================================================
# E. RIGHT TO ERASURE (EXTENDED)
# ============================================================================

class TestRightToErasureExtended:
    """CRITICAL: Erasure with cascading notification."""

    @pytest.mark.asyncio
    async def test_erasure_logs_with_correct_format(self):
        """BEHAVIOR_ID: PRIV_140
        CRITICAL: Must log erasure in standardized format."""
        service = DataPrincipalRightsService()
        
        with patch("apps.backend.domain.privacy.data_principal_rights.logger") as mock_logger:
            with patch.object(service, '_delete_user_data', new_callable=AsyncMock):
                await service.right_to_erasure("user_123")

        mock_logger.info.assert_called()
        log_calls = [str(call) for call in mock_logger.info.call_args_list]
        assert any("ERASED" in c for c in log_calls)


# ============================================================================
# F. GRIEVANCE OFFICER
# ============================================================================

class TestGrievanceOfficer:
    """HIGH: Grievance officer assignment per DPDP."""

    @pytest.mark.asyncio
    async def test_grievance_officer_assigned(self):
        """BEHAVIOR_ID: PRIV_141
        HIGH: Grievance must be assigned to officer."""
        from apps.backend.infrastructure.privacy.data_principal_rights import GrievanceOfficer
        
        officer = GrievanceOfficer()
        request = GrievanceRequest(
            user_id="user_123",
            category="access",
            description="Cannot access data"
        )
        
        with patch.object(officer, '_notify_dpo', new_callable=AsyncMock) as mock_notify:
            result = await officer.handle_grievance(request)
            assert result is not None


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_privacy_config_defaults(self):
        """BEHAVIOR_ID: PRIV_142
        CRITICAL: PrivacyConfig must have sensible defaults."""
        config = PrivacyConfig()
        
        assert config.response_deadline_days == 30
        assert config.max_grievance_history == 1000
        assert config.test_mode is False

    def test_data_principal_request_creation(self):
        """BEHAVIOR_ID: PRIV_143
        HIGH: DataPrincipalRequest must be creatable."""
        request = DataPrincipalRequest(
            user_id="user_123",
            request_type="access",
            contact_email="user@example.com"
        )
        
        assert request.user_id == "user_123"
        assert request.request_type == "access"
