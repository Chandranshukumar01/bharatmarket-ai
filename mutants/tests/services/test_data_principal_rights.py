"""Tests for DPDP Compliance - Data Principal Rights.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @compliance-checker, @test-runner-validator, @micro-security-auditor
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = [pytest.mark.unit, pytest.mark.security]

from datetime import datetime
from unittest.mock import patch, AsyncMock, MagicMock

from backend.services.data_principal_rights import (
    DataPrincipalRightsService,
    GrievanceRequest,
    GrievanceOfficer,
)


class TestDataPrincipalRightsService:
    """Test suite for DPDP Act 2023 Data Principal Rights."""

    @pytest.fixture(autouse=True)
    def mock_db(self):
        """Mock SQLAlchemy async session for industrial verification."""
        with patch("backend.services.db.get_async_session") as mock_db_get, patch(
            "backend.services.persistence.get_async_session", create=True
        ) as mock_pers_get, patch(
            "backend.services.data_principal_rights.get_async_session", create=True
        ) as mock_rights_get:
            session = AsyncMock()
            # Ensure mock_get returns a context manager that actually yields the session
            cm = MagicMock()
            cm.__aenter__ = AsyncMock(return_value=session)
            cm.__aexit__ = AsyncMock(return_value=None)

            # Configure default scalar() to return None for negative tests
            session.execute.return_value.scalar.return_value = None
            # FIX: Configure scalar_one_or_none() which is used by production code
            session.execute.return_value.scalar_one_or_none.return_value = None
            session.execute.return_value.scalars.return_value.all.return_value = []

            mock_db_get.return_value = cm
            if mock_pers_get:
                mock_pers_get.return_value = cm
            if mock_rights_get:
                mock_rights_get.return_value = cm

            yield session

    @pytest.fixture
    def rights_service(self):
        """Create fresh rights service for each test."""
        return DataPrincipalRightsService()

    @pytest.fixture
    def sample_user_id(self):
        return "user_001_test"

    # ============================================================================
    # 1. Right to Access Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_right_to_access(self, rights_service, sample_user_id, mock_db):
        """Test Section 12(1) - Right to obtain confirmation and summary."""
        # Arrange - Mock the return from get_user_data_summary
        with patch(
            "backend.services.persistence.get_user_data_summary", new_callable=AsyncMock
        ) as mock_summary:
            mock_summary.return_value = {
                "user_id": sample_user_id,
                "campaigns_count": 5,
                "last_active": datetime.utcnow().isoformat(),
                "data_retention_days": 365,
                "analytics_stored": True,
            }
            result = await rights_service.right_to_access(sample_user_id)

        # Assert
        assert result["user_id"] == sample_user_id
        assert "data_summary" in result
        assert "campaigns_count" in result["data_summary"]
        assert "analytics_stored" in result["data_summary"]
        assert "processing_purposes" in result
        assert "data_retention_days" in result
        assert "generated_at" in result

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_right_to_access_processing_purposes(
        self, rights_service, sample_user_id, mock_db
    ):
        """Test that processing purposes are documented."""
        # Act
        result = await rights_service.right_to_access(sample_user_id)

        # Assert - DPDP requires disclosure of processing purposes
        purposes = result["processing_purposes"]
        assert len(purposes) > 0
        assert "campaign_generation" in purposes

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_right_to_access_retention_policy(
        self, rights_service, sample_user_id, mock_db
    ):
        """Test that data retention policy is disclosed."""
        # Act
        result = await rights_service.right_to_access(sample_user_id)

        # Assert - DPDP requires disclosure of retention period
        assert result["data_retention_days"] > 0
        assert result["data_retention_days"] == 365  # As per implementation

    # ============================================================================
    # 2. Right to Correction Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_right_to_correction(self, rights_service, sample_user_id):
        """Test Section 12(2) - Right to correction of personal data."""
        # Arrange
        corrections = {
            "name": "Corrected Name",
            "email": "corrected@example.com",
        }

        # Act
        with patch.object(
            rights_service, "_update_user_data", new_callable=AsyncMock
        ) as mock_update:
            result = await rights_service.right_to_correction(
                sample_user_id, corrections
            )

            # Assert
            assert result is True
            assert mock_update.call_count == 2  # Two fields updated

    @pytest.mark.asyncio
    async def test_right_to_correction_audit_logging(
        self, rights_service, sample_user_id
    ):
        """Test that corrections are audit logged."""
        # Arrange
        corrections = {"name": "New Name"}

        # Act & Assert
        with patch("backend.services.data_principal_rights.logger") as mock_logger:
            await rights_service.right_to_correction(sample_user_id, corrections)

            assert mock_logger.info.called
            log_calls = [call[0][0] for call in mock_logger.info.call_args_list]
            assert any("DATA_CORRECTED" in call for call in log_calls)
            assert any(sample_user_id in call for call in log_calls)

    @pytest.mark.asyncio
    async def test_right_to_correction_empty_corrections(
        self, rights_service, sample_user_id
    ):
        """Test correction with empty data."""
        # Act
        result = await rights_service.right_to_correction(sample_user_id, {})

        # Assert - Should still succeed, just no updates
        assert result is True

    # ============================================================================
    # 3. Right to Erasure Tests
    # ============================================================================

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_right_to_erasure(self, rights_service, sample_user_id):
        """Test Section 12(3) - Right to erasure (right to be forgotten)."""
        # Arrange
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ) as mock_delete_data, patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ) as mock_delete_analytics, patch(
            "backend.services.consent_manager.consent_manager.withdraw_consent",
            new_callable=AsyncMock,
        ) as mock_withdraw:
            # Act
            result = await rights_service.right_to_erasure(sample_user_id)

            # Assert
            assert result is True
            mock_delete_data.assert_called_once_with(sample_user_id)
            mock_delete_analytics.assert_called_once_with(sample_user_id)

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_right_to_erasure_withdraws_all_consents(
        self, rights_service, sample_user_id
    ):
        """Test that erasure withdraws all consents."""
        # Arrange

        # Act
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ), patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ), patch.object(
            rights_service, "_withdraw_all_consents", new_callable=AsyncMock
        ) as mock_withdraw_all:
            await rights_service.right_to_erasure(sample_user_id)

            # Assert
            mock_withdraw_all.assert_called_once_with(sample_user_id)

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_right_to_erasure_audit_logging(self, rights_service, sample_user_id):
        """Test that erasure is audit logged."""
        # Act & Assert
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ), patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ), patch("backend.services.data_principal_rights.logger") as mock_logger:
            await rights_service.right_to_erasure(sample_user_id)

            assert mock_logger.info.called
            log_calls = [c[0][0] for c in mock_logger.info.call_args_list]
            assert any("DATA_ERASED" in call for call in log_calls)
            assert any(sample_user_id in call for call in log_calls)

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_erasure_cascading_persistence(self, rights_service, sample_user_id):
        """Test erasure cascades to persistence layer."""
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ) as mock_persist:
            await rights_service.right_to_erasure(sample_user_id)
            mock_persist.assert_called_once_with(sample_user_id)

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_erasure_cascading_analytics(self, rights_service, sample_user_id):
        """Test erasure cascades to analytics store."""
        with patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ) as mock_analytics:
            await rights_service.right_to_erasure(sample_user_id)
            mock_analytics.assert_called_once_with(sample_user_id)

    @pytest.mark.asyncio
    async def test_erasure_partial_failure_handling(
        self, rights_service, sample_user_id
    ):
        """Test graceful degradation when one cascade fails."""
        with patch(
            "backend.services.persistence.delete_user_data",
            new_callable=AsyncMock,
            side_effect=Exception("Persist fail"),
        ):
            with patch(
                "backend.services.analytics_store.delete_user_analytics",
                new_callable=AsyncMock,
            ) as mock_analytics:
                # Should complete despite persistence failure
                result = await rights_service.right_to_erasure(sample_user_id)
                mock_analytics.assert_called_once()

    @pytest.mark.asyncio
    async def test_erasure_audit_trail(self, rights_service, sample_user_id):
        """Test complete erasure logging for audit."""
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ), patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ), patch("backend.services.data_principal_rights.logger") as mock_logger:
            await rights_service.right_to_erasure(sample_user_id)

            # Verify audit trail
            log_calls = [call[0][0] for call in mock_logger.info.call_args_list]
            assert any("ERASE" in call.upper() for call in log_calls)
            assert any(sample_user_id in call for call in log_calls)

    # ============================================================================
    # 4. Right to Grievance Redressal Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_right_to_grievance(self, rights_service, sample_user_id, mock_db):
        """Test Section 12(4) - Right to grievance redressal."""
        # Arrange
        complaint = GrievanceRequest(
            user_id=sample_user_id,
            category="access",
            description="Cannot access my data",
            contact_email="user@example.com",
        )

        # Act
        with patch(
            "backend.services.persistence.save_grievance_ticket", new_callable=AsyncMock
        ) as mock_store:
            mock_store.return_value = True
            grievance_id = await rights_service.right_to_grievance(complaint)

            # Assert
            assert grievance_id is not None
            assert grievance_id.startswith("GRV-")
            mock_store.assert_called_once()

    @pytest.mark.asyncio
    async def test_grievance_acknowledgment_within_24h(
        self, rights_service, sample_user_id
    ):
        """Test DPDP requirement: Auto-acknowledgment within 24 hours."""
        # Arrange
        complaint = GrievanceRequest(
            user_id=sample_user_id,
            category="correction",
            description="My data is incorrect",
            contact_email="user@example.com",
        )

        # Act
        before_time = datetime.utcnow()
        grievance_id = await rights_service.right_to_grievance(complaint)
        after_time = datetime.utcnow()

        # Assert
        assert grievance_id is not None
        # Grievance filed immediately (acknowledgment within 24h requirement met)
        assert (
            after_time - before_time
        ).total_seconds() < 1  # Very fast acknowledgment

    @pytest.mark.asyncio
    async def test_grievance_categories(self, rights_service, sample_user_id):
        """Test grievance with different categories."""
        # Arrange
        categories = ["access", "correction", "erasure", "breach", "other"]

        # Act & Assert
        for category in categories:
            complaint = GrievanceRequest(
                user_id=sample_user_id,
                category=category,
                description=f"Test {category} grievance",
                contact_email="user@example.com",
            )
            grievance_id = await rights_service.right_to_grievance(complaint)
            assert grievance_id is not None

    @pytest.mark.asyncio
    async def test_grievance_with_attachments(self, rights_service, sample_user_id):
        """Test grievance with supporting documents."""
        # Arrange
        complaint = GrievanceRequest(
            user_id=sample_user_id,
            category="breach",
            description="Data breach incident",
            contact_email="user@example.com",
            attachments=["screenshot.png", "log.txt"],
        )

        # Act
        grievance_id = await rights_service.right_to_grievance(complaint)

        # Assert
        assert grievance_id is not None

    # ============================================================================
    # 5. Grievance Officer Tests
    # ============================================================================

    def test_grievance_officer_creation(self):
        """Test grievance officer initialization."""
        # Arrange & Act
        officer = GrievanceOfficer()

        # Assert
        assert officer.name == "Data Protection Officer"
        assert officer.email == "dpo@bharatmarket.ai"
        assert officer.response_sla_days == 30  # DPDP requirement

    def test_grievance_officer_contact_info(self):
        """Test DPO contact information for privacy notices."""
        # Arrange
        officer = GrievanceOfficer()

        # Act
        contact = officer.get_contact_info()

        # Assert - DPDP requires DPO contact info in privacy notices
        assert "name" in contact
        assert "email" in contact
        assert "phone" in contact
        assert "working_hours" in contact
        assert "response_sla" in contact
        assert "30 days" in contact["response_sla"]

    # ============================================================================
    # 6. DPDP Compliance Specific Tests
    # ============================================================================

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_access_response_time_sla(self, rights_service, sample_user_id):
        """Test DPDP requirement: Access request response within reasonable time."""
        # Act
        import time

        start_time = time.time()
        result = await rights_service.right_to_access(sample_user_id)
        end_time = time.time()

        # Assert
        assert result is not None
        # Should respond quickly (in practice, DPDP allows up to 30 days)
        assert (end_time - start_time) < 5  # Should be very fast

    @pytest.mark.asyncio
    async def test_correction_immediate_effect(self, rights_service, sample_user_id):
        """Test that corrections take effect immediately."""
        # Arrange
        corrections = {"name": "Updated Name"}

        # Act
        with patch.object(
            rights_service, "_update_user_data", new_callable=AsyncMock
        ) as mock_update:
            result = await rights_service.right_to_correction(
                sample_user_id, corrections
            )

            # Assert
            assert result is True
            # Updates should be applied immediately
            mock_update.assert_awaited()

    @pytest.mark.asyncio
    @pytest.mark.persistence
    async def test_erasure_cascades_to_all_systems(
        self, rights_service, sample_user_id
    ):
        """Test DPDP requirement: Erasure must cascade to all data processors."""
        # Act & Assert
        with patch(
            "backend.services.persistence.delete_user_data", new_callable=AsyncMock
        ) as mock_campaigns, patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock,
        ) as mock_analytics:
            await rights_service.right_to_erasure(sample_user_id)

            # Should delete from all systems
            mock_campaigns.assert_called_once_with(sample_user_id)
            mock_analytics.assert_called_once_with(sample_user_id)

    @pytest.mark.asyncio
    async def test_grievance_unique_id_generation(self, rights_service, sample_user_id):
        """Test that each grievance gets a unique ID."""
        # Arrange
        complaint1 = GrievanceRequest(
            user_id=sample_user_id,
            category="access",
            description="First complaint",
            contact_email="user@example.com",
        )
        complaint2 = GrievanceRequest(
            user_id=sample_user_id,
            category="correction",
            description="Second complaint",
            contact_email="user@example.com",
        )

        # Act
        grievance_id1 = await rights_service.right_to_grievance(complaint1)
        # Small delay to ensure different timestamp
        import asyncio

        await asyncio.sleep(0.01)
        grievance_id2 = await rights_service.right_to_grievance(complaint2)

        # Assert
        assert grievance_id1.startswith("GRV-")
        assert grievance_id2.startswith("GRV-")
        # IDs should be different (different timestamps)
        assert grievance_id1 != grievance_id2

    def test_dpo_response_sla_compliance(self):
        """Test DPDP requirement: 30-day response SLA for grievances."""
        # Arrange
        officer = GrievanceOfficer()

        # Assert
        assert officer.response_sla_days == 30
        contact = officer.get_contact_info()
        assert "30 days" in contact["response_sla"]

    def test_grievance_sla_metadata_tracking(self):
        """Test SLA metadata is tracked for each grievance."""
        # Arrange
        officer = GrievanceOfficer()

        # Act
        sla_info = officer.get_sla_metadata()

        # Assert - Verify SLA metadata structure
        assert "response_sla_days" in sla_info
        assert "escalation_threshold_days" in sla_info
        assert sla_info["response_sla_days"] == 30

    def test_grievance_escalation_threshold(self):
        """Test escalation triggers at 80% of SLA."""
        # Arrange
        officer = GrievanceOfficer()

        # Act
        threshold = officer.get_escalation_threshold()

        # Assert - 80% of 30 days = 24 days
        assert threshold == 24

    def test_grievance_id_format_validation(self):
        """Test grievance ID format GRV-YYYYMMDD-XXXX."""
        # Arrange
        from datetime import datetime

        # Act - Create grievance and check ID format
        officer = GrievanceOfficer()
        grievance_id = officer.generate_grievance_id()

        # Assert
        assert grievance_id.startswith("GRV-")
        parts = grievance_id.split("-")
        assert len(parts) == 3
        # Date part should be valid
        datetime.strptime(parts[1], "%Y%m%d")
        # Sequence should be 4 digits
        assert len(parts[2]) == 4
        assert parts[2].isdigit()

    # ============================================================================
    # 7. Internal Method Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_update_user_data_logging(self, rights_service, sample_user_id):
        """Test that user data updates are logged."""
        # Act & Assert
        with patch("backend.services.data_principal_rights.logger") as mock_logger:
            await rights_service._update_user_data(sample_user_id, "name", "New Value")

            assert mock_logger.info.called
            log_call = mock_logger.info.call_args[0][0]
            assert sample_user_id in log_call
            assert "name" in log_call

    @pytest.mark.asyncio
    async def test_store_complaint_logging(self, rights_service, sample_user_id):
        """Test that complaint storage is logged."""
        # Arrange
        complaint = GrievanceRequest(
            user_id=sample_user_id,
            category="breach",
            description="Security incident",
            contact_email="user@example.com",
        )

        # Act & Assert
        with patch("backend.services.data_principal_rights.logger") as mock_logger:
            await rights_service._store_complaint("GRV-20260101-0001", complaint)

            assert mock_logger.info.called
            log_call = mock_logger.info.call_args[0][0]
            assert "GRV-20260101-0001" in log_call
            assert sample_user_id in log_call
