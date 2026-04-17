"""Comprehensive tests for data_principal_rights.py and consent_manager.py - Phase 6+ coverage push toward 70%.

Targets:
- data_principal_rights.py (288 lines, 0% -> 70%+)
- consent_manager.py (400 lines, 0% -> 60%+)
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime


# ============================================================================
# Data Principal Rights Tests
# ============================================================================


class TestGrievanceRequest:
    """Tests for GrievanceRequest model."""

    def test_grievance_request_creation(self):
        """Test creating GrievanceRequest."""
        from backend.services.data_principal_rights import GrievanceRequest

        request = GrievanceRequest(
            user_id="user_123",
            category="access",
            description="I need access to my data",
            contact_email="user@example.com",
            attachments=["file1.pdf"],
        )

        assert request.user_id == "user_123"
        assert request.category == "access"
        assert request.description == "I need access to my data"
        assert request.contact_email == "user@example.com"
        assert request.attachments == ["file1.pdf"]

    def test_grievance_request_minimal(self):
        """Test creating GrievanceRequest with minimal data."""
        from backend.services.data_principal_rights import GrievanceRequest

        request = GrievanceRequest(
            user_id="user_123",
            category="erasure",
            description="Delete my data",
            contact_email="user@example.com",
        )

        assert request.attachments is None


class TestRightToAccess:
    """Tests for right_to_access method."""

    @pytest.mark.asyncio
    async def test_right_to_access_success(self):
        """Test successful data access request."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch(
            "backend.services.data_principal_rights.get_user_data_summary"
        ) as mock_summary:
            mock_summary.return_value = {"campaigns_count": 5, "user_id": "user_123"}

            with patch("backend.services.data_principal_rights.logger") as mock_logger:
                result = await service.right_to_access("user_123")

                assert result["user_id"] == "user_123"
                assert result["status"] == "complete"
                assert "export_reference_id" in result
                assert "export_hash" in result
                assert result["data_summary"]["campaigns_count"] == 5
                assert result["data_retention_days"] == 365

    @pytest.mark.asyncio
    async def test_right_to_access_no_data(self):
        """Test access request when no data available."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch(
            "backend.services.data_principal_rights.get_user_data_summary"
        ) as mock_summary:
            mock_summary.return_value = None

            result = await service.right_to_access("user_123")

            assert result["status"] == "partial"
            assert result["data_summary"]["error"] == "data_unavailable"

    @pytest.mark.asyncio
    async def test_right_to_access_error_response(self):
        """Test access request when summary returns error."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch(
            "backend.services.data_principal_rights.get_user_data_summary"
        ) as mock_summary:
            mock_summary.return_value = {"error": "database_error"}

            with patch("backend.services.data_principal_rights.logger") as mock_logger:
                result = await service.right_to_access("user_123")

                assert result["status"] == "partial"
                mock_logger.warning.assert_called_once()


class TestRightToCorrection:
    """Tests for right_to_correction method."""

    @pytest.mark.asyncio
    async def test_right_to_correction_success(self):
        """Test successful data correction."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch.object(
            service, "_update_user_data", new_callable=AsyncMock
        ) as mock_update:
            with patch("backend.services.data_principal_rights.logger") as mock_logger:
                result = await service.right_to_correction(
                    "user_123", {"name": "New Name", "email": "new@example.com"}
                )

                assert result is True
                assert mock_update.call_count == 2
                mock_logger.info.assert_called_once()


class TestRightToErasure:
    """Tests for right_to_erasure method."""

    @pytest.mark.asyncio
    async def test_right_to_erasure_success(self):
        """Test successful data erasure."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch(
            "backend.services.data_principal_rights.delete_user_data"
        ) as mock_delete:
            mock_delete.return_value = True

            with patch(
                "backend.services.data_principal_rights.delete_user_analytics"
            ) as mock_analytics:
                mock_analytics.return_value = True

                with patch(
                    "backend.services.data_principal_rights.consent_manager"
                ) as mock_consent:
                    with patch(
                        "backend.services.data_principal_rights.logger"
                    ) as mock_logger:
                        result = await service.right_to_erasure("user_123")

                        assert result is True

    @pytest.mark.asyncio
    async def test_right_to_erasure_partial_failure(self):
        """Test erasure when some steps fail."""
        from backend.services.data_principal_rights import DataPrincipalRightsService

        service = DataPrincipalRightsService()

        with patch(
            "backend.services.data_principal_rights.delete_user_data"
        ) as mock_delete:
            mock_delete.return_value = True

            with patch(
                "backend.services.data_principal_rights.delete_user_analytics"
            ) as mock_analytics:
                mock_analytics.side_effect = Exception("Analytics error")

                with patch("backend.services.data_principal_rights.consent_manager"):
                    with patch(
                        "backend.services.data_principal_rights.logger"
                    ) as mock_logger:
                        result = await service.right_to_erasure("user_123")

                        # Should still return True if main deletion succeeded
                        assert result is True


class TestFileGrievance:
    """Tests for file_grievance method."""

    @pytest.mark.asyncio
    async def test_file_grievance_success(self):
        """Test successful grievance filing."""
        from backend.services.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService()

        request = GrievanceRequest(
            user_id="user_123",
            category="access",
            description="I cannot access my data",
            contact_email="user@example.com",
        )

        with patch("backend.services.data_principal_rights.logger") as mock_logger:
            with patch(
                "backend.services.data_principal_rights.datetime"
            ) as mock_datetime:
                mock_datetime.utcnow.return_value = datetime(2024, 1, 1, 12, 0, 0)

                result = await service.file_grievance(request)

                assert result["status"] == "filed"
                assert result["user_id"] == "user_123"
                assert "reference_id" in result
                assert result["category"] == "access"


# ============================================================================
# Consent Manager Tests
# ============================================================================


class TestConsentPurpose:
    """Tests for ConsentPurpose enum."""

    def test_consent_purpose_values(self):
        """Test ConsentPurpose enum values."""
        from backend.services.consent_manager import ConsentPurpose

        assert ConsentPurpose.AUTHENTICATION == "authentication"
        assert ConsentPurpose.CAMPAIGN_GENERATION == "campaign_generation"
        assert ConsentPurpose.ANALYTICS == "analytics"
        assert ConsentPurpose.MARKETING == "marketing"
        assert ConsentPurpose.THIRD_PARTY_SHARING == "third_party_sharing"


class TestConsentStatus:
    """Tests for ConsentStatus enum."""

    def test_consent_status_values(self):
        """Test ConsentStatus enum values."""
        from backend.services.consent_manager import ConsentStatus

        assert ConsentStatus.GRANTED == "granted"
        assert ConsentStatus.WITHDRAWN == "withdrawn"
        assert ConsentStatus.EXPIRED == "expired"
        assert ConsentStatus.PENDING == "pending"


class TestConsentRecord:
    """Tests for ConsentRecord model."""

    def test_consent_record_creation(self):
        """Test creating ConsentRecord."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        record = ConsentRecord(
            consent_id="test_consent_001",
            user_id="user_123",
            purpose=ConsentPurpose.CAMPAIGN_GENERATION,
            status=ConsentStatus.GRANTED,
            version="1.0",
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
        )

        assert record.consent_id == "test_consent_001"
        assert record.user_id == "user_123"
        assert record.purpose == ConsentPurpose.CAMPAIGN_GENERATION
        assert record.status == ConsentStatus.GRANTED
        assert record.version == "1.0"

    def test_consent_id_validation_hex(self):
        """Test consent_id validation with hex token."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        # Valid 16-char hex token
        record = ConsentRecord(
            consent_id="a1b2c3d4e5f67890",
            user_id="user_123",
            purpose=ConsentPurpose.ANALYTICS,
            status=ConsentStatus.GRANTED,
            version="1.0",
        )

        assert record.consent_id == "a1b2c3d4e5f67890"

    def test_consent_id_validation_uuid(self):
        """Test consent_id validation with UUID."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        # Valid UUID format
        record = ConsentRecord(
            consent_id="12345678-1234-5678-1234-567812345678",
            user_id="user_123",
            purpose=ConsentPurpose.MARKETING,
            status=ConsentStatus.GRANTED,
            version="1.0",
        )

        assert record.consent_id == "12345678-1234-5678-1234-567812345678"

    def test_consent_id_validation_alphanumeric(self):
        """Test consent_id validation with alphanumeric."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        # Valid alphanumeric starting with letter
        record = ConsentRecord(
            consent_id="test_consent_001",
            user_id="user_123",
            purpose=ConsentPurpose.AUTHENTICATION,
            status=ConsentStatus.GRANTED,
            version="1.0",
        )

        assert record.consent_id == "test_consent_001"

    def test_consent_id_validation_invalid(self):
        """Test consent_id validation with invalid format."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        # Invalid: too short
        with pytest.raises(ValueError):
            ConsentRecord(
                consent_id="ab",
                user_id="user_123",
                purpose=ConsentPurpose.ANALYTICS,
                status=ConsentStatus.GRANTED,
                version="1.0",
            )

    def test_to_audit_log(self):
        """Test converting ConsentRecord to audit log format."""
        from backend.services.consent_manager import (
            ConsentRecord,
            ConsentPurpose,
            ConsentStatus,
        )

        record = ConsentRecord(
            consent_id="test_001",
            user_id="user_123",
            purpose=ConsentPurpose.CAMPAIGN_GENERATION,
            status=ConsentStatus.GRANTED,
            version="1.0",
            granted_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        audit_log = record.to_audit_log()

        assert audit_log["consent_id"] == "test_001"
        assert audit_log["user_id"] == "user_123"
        assert audit_log["purpose"] == "campaign_generation"
        assert audit_log["status"] == "granted"
        assert "audit_hash" in audit_log
        assert len(audit_log["audit_hash"]) == 64  # SHA256 hex


class TestConsentManagerInit:
    """Tests for ConsentManager initialization."""

    def test_initialization(self):
        """Test ConsentManager initialization."""
        from backend.services.consent_manager import ConsentManager

        with patch("backend.services.consent_manager.get_async_session"):
            manager = ConsentManager()

            assert manager._cache == {}
            assert manager._version == "1.0"


class TestRecordConsent:
    """Tests for record_consent method."""

    @pytest.mark.asyncio
    async def test_record_consent_new(self):
        """Test recording new consent."""
        from backend.services.consent_manager import (
            ConsentManager,
            ConsentPurpose,
            ConsentStatus,
        )

        with patch(
            "backend.services.consent_manager.get_async_session"
        ) as mock_get_session:
            mock_session = MagicMock()
            mock_get_session.return_value.__aenter__ = AsyncMock(
                return_value=mock_session
            )
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)

            # Mock no existing consent
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = None
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.add = MagicMock()
            mock_session.commit = AsyncMock()

            with patch(
                "backend.services.consent_manager.save_consent_audit"
            ) as mock_save:
                manager = ConsentManager()

                result = await manager.record_consent(
                    user_id="user_123",
                    purpose=ConsentPurpose.CAMPAIGN_GENERATION,
                    ip_address="192.168.1.1",
                )

                assert result.status == ConsentStatus.GRANTED
                assert result.purpose == ConsentPurpose.CAMPAIGN_GENERATION
                assert result.user_id == "user_123"


class TestVerifyConsent:
    """Tests for verify_consent method."""

    @pytest.mark.asyncio
    async def test_verify_consent_granted(self):
        """Test verifying granted consent."""
        from backend.services.consent_manager import (
            ConsentManager,
            ConsentPurpose,
            ConsentStatus,
            ConsentRecord,
        )

        manager = ConsentManager()

        # Add granted consent to cache
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user_123",
            purpose=ConsentPurpose.CAMPAIGN_GENERATION,
            status=ConsentStatus.GRANTED,
            version="1.0",
            granted_at=datetime.utcnow(),
        )
        manager._cache[("user_123", ConsentPurpose.CAMPAIGN_GENERATION)] = record

        result = await manager.verify_consent(
            "user_123", ConsentPurpose.CAMPAIGN_GENERATION
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_verify_consent_withdrawn(self):
        """Test verifying withdrawn consent."""
        from backend.services.consent_manager import (
            ConsentManager,
            ConsentPurpose,
            ConsentStatus,
            ConsentRecord,
        )

        manager = ConsentManager()

        # Add withdrawn consent to cache
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user_123",
            purpose=ConsentPurpose.MARKETING,
            status=ConsentStatus.WITHDRAWN,
            version="1.0",
            granted_at=datetime.utcnow(),
            withdrawn_at=datetime.utcnow(),
        )
        manager._cache[("user_123", ConsentPurpose.MARKETING)] = record

        result = await manager.verify_consent("user_123", ConsentPurpose.MARKETING)

        assert result is False

    @pytest.mark.asyncio
    async def test_verify_consent_no_record(self):
        """Test verifying consent with no record."""
        from backend.services.consent_manager import ConsentManager, ConsentPurpose

        manager = ConsentManager()

        result = await manager.verify_consent("user_123", ConsentPurpose.ANALYTICS)

        assert result is False


class TestWithdrawConsent:
    """Tests for withdraw_consent method."""

    @pytest.mark.asyncio
    async def test_withdraw_consent_success(self):
        """Test successful consent withdrawal."""
        from backend.services.consent_manager import (
            ConsentManager,
            ConsentPurpose,
            ConsentStatus,
            ConsentRecord,
        )

        with patch(
            "backend.services.consent_manager.get_async_session"
        ) as mock_get_session:
            mock_session = MagicMock()
            mock_get_session.return_value.__aenter__ = AsyncMock(
                return_value=mock_session
            )
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)

            # Mock existing consent
            mock_consent = MagicMock()
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.return_value = mock_consent
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_session.commit = AsyncMock()

            with patch(
                "backend.services.consent_manager.save_consent_audit"
            ) as mock_save:
                manager = ConsentManager()

                # Pre-populate cache
                record = ConsentRecord(
                    consent_id="test_001",
                    user_id="user_123",
                    purpose=ConsentPurpose.MARKETING,
                    status=ConsentStatus.GRANTED,
                    version="1.0",
                    granted_at=datetime.utcnow(),
                )
                manager._cache[("user_123", ConsentPurpose.MARKETING)] = record

                result = await manager.withdraw_consent(
                    "user_123", ConsentPurpose.MARKETING
                )

                assert result is True


class TestGetConsentManager:
    """Tests for get_consent_manager function."""

    def test_get_consent_manager_singleton(self):
        """Test get_consent_manager returns singleton."""
        from backend.services.consent_manager import (
            get_consent_manager,
            reset_consent_manager,
        )

        reset_consent_manager()

        with patch("backend.services.consent_manager.get_async_session"):
            manager1 = get_consent_manager()
            manager2 = get_consent_manager()

            assert manager1 is manager2

    def test_reset_consent_manager(self):
        """Test reset_consent_manager clears singleton."""
        from backend.services.consent_manager import (
            get_consent_manager,
            reset_consent_manager,
        )

        with patch("backend.services.consent_manager.get_async_session"):
            manager1 = get_consent_manager()
            reset_consent_manager()
            manager2 = get_consent_manager()

            assert manager1 is not manager2
