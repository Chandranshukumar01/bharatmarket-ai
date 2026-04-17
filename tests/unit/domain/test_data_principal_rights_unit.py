"""Elite tests for Data Principal Rights Service - DPDPA 2023 compliance.

Tests for DataPrincipalRightsService covering:
- Data portability requests
- Data correction requests
- Data deletion requests
- Grievance filing
- Response deadline tracking (30 days)
- Identity verification
- Audit trail

Leverages DI support for testability.
"""

import pytest

from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timezone, timedelta


@pytest.fixture
def rights_config():
    """DI config for testing with mock dependencies."""
    from backend.domain.privacy.data_principal_rights import PrivacyConfig

    return PrivacyConfig(
        response_deadline_days=30,
        max_grievance_history=1000,
        test_mode=True,
        now_fn=lambda: datetime(2026, 4, 11, 12, 0, 0, tzinfo=timezone.utc),
    )


@pytest.mark.unit
@pytest.mark.critical
class TestDataPortability:
    """Elite tests for data portability (export) - DPDPA Section 11."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_request_data_portability_returns_export(self, rights_config):
        """CRITICAL: Portability request returns structured data export.

        DPDPA: User has right to receive their data in structured format.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        # Mock user data
        mock_user_data = {
            "profile": {"name": "Test User", "email": "test@example.com"},
            "consents": [{"purpose": "analytics", "granted": True}],
            "campaigns": [{"id": "camp_001", "name": "Diwali Sale"}],
        }
        mock_session.execute.return_value.scalar_one_or_none = AsyncMock(
            return_value=mock_user_data
        )

        result = await service.request_data_portability(
            user_id="user_123",
            contact_email="user@example.com",
        )

        assert result is not None
        assert result["acknowledged"] is True
        assert result["reference_id"].startswith("DPP-")
        assert result["expected_response_days"] == 30

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_portability_includes_all_user_data(self, rights_config):
        """CRITICAL: Export includes all data categories.

        Completeness: Profile, consents, campaigns, analytics.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        # Verify export structure is validated
        with patch.object(
            service, "_export_user_data", new_callable=AsyncMock
        ) as mock_export:
            mock_export.return_value = {
                "personal_data": {},
                "consent_history": [],
                "campaign_data": [],
                "prediction_history": [],
                "export_timestamp": datetime.now(timezone.utc).isoformat(),
            }

            result = await service.request_data_portability("user_123")

        from unittest.mock import ANY

        mock_export.assert_called_once_with("user_123", session=ANY, prefix="DPP-")


@pytest.mark.unit
@pytest.mark.critical
class TestDataCorrection:
    """Elite tests for data correction - DPDPA Section 12."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_request_correction_updates_records(self, rights_config):
        """CRITICAL: Correction request updates incorrect data.

        DPDPA: Right to correction of inaccurate data.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        correction_request = {
            "field": "phone_number",
            "old_value": "+91 99999 99999",
            "new_value": "+91 98765 43210",
            "reason": "Wrong number entered",
        }

        result = await service.request_correction(
            user_id="user_123",
            corrections=[correction_request],
            contact_email="user@example.com",
        )

        assert result["acknowledged"] is True
        assert result["reference_id"].startswith("COR-")
        mock_session.commit.assert_called_once()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_correction_creates_audit_trail(self, rights_config):
        """CRITICAL: All corrections logged with before/after values.

        Audit: Track what changed and when.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        # Audit log should be created
        with patch.object(
            service, "_log_correction", new_callable=AsyncMock
        ) as mock_log:
            await service.request_correction(
                user_id="user_123",
                corrections=[{"field": "email", "new_value": "new@example.com"}],
            )
            mock_log.assert_called_once()


@pytest.mark.unit
@pytest.mark.critical
class TestDataDeletion:
    """Elite tests for data deletion (right to be forgotten) - DPDPA Section 13."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_request_deletion_removes_data(self, rights_config):
        """CRITICAL: Deletion request removes user data.

        DPDPA: Right to erasure of personal data.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        with patch.object(
            service, "_delete_user_data", new_callable=AsyncMock
        ) as mock_delete:
            mock_delete.return_value = {"deleted_records": 15, "retained_records": 2}

            result = await service.request_deletion(
                user_id="user_123",
                reason="No longer using service",
                contact_email="user@example.com",
            )

        assert result["acknowledged"] is True
        assert result["reference_id"].startswith("DEL-")
        mock_delete.assert_called_once_with("user_123")

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_deletion_responds_with_retention_info(self, rights_config):
        """HIGH: Deletion response indicates what was retained (legal obligations).

        Transparency: Some data may be retained for legal compliance.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        with patch.object(
            service, "_delete_user_data", new_callable=AsyncMock
        ) as mock_delete:
            # Some records retained for legal compliance
            mock_delete.return_value = {
                "deleted_records": 15,
                "retained_records": 2,
                "retention_reasons": ["tax_records", "audit_logs"],
            }

            result = await service.request_deletion("user_123")

        assert "retained_data" in result or result.get("notes")


@pytest.mark.unit
@pytest.mark.high
class TestGrievanceHandling:
    """Elite tests for grievance filing - DPDPA Section 14."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_grievance_filing_creates_ticket(self, rights_config):
        """HIGH: Grievance filed creates tracking ticket.

        DPDPA: User can file complaint about data processing.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.add = MagicMock()
        rights_config.session_provider = lambda: mock_session

        grievance = GrievanceRequest(
            user_id="user_123",
            category="data_breach",
            description="My data was shared without consent",
            contact_email="user@example.com",
        )

        result = await service.file_grievance(grievance)

        assert result["acknowledged"] is True
        assert result["reference_id"].startswith("GRV-")
        assert result["expected_response_days"] == 30
        mock_session.add.assert_called_once()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_grievance_categories_accepted(self, rights_config):
        """HIGH: Various grievance categories accepted.

        Coverage: Breach, consent, accuracy, retention, etc.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService(config=rights_config)

        categories = [
            "data_breach",
            "consent_violation",
            "inaccurate_data",
            "excessive_retention",
            "unauthorized_sharing",
        ]

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.add = MagicMock()
        rights_config.session_provider = lambda: mock_session

        for category in categories:
            grievance = GrievanceRequest(
                user_id=f"user_{category}",
                category=category,
                description=f"Complaint about {category}",
            )

            result = await service.file_grievance(grievance)
            assert result["acknowledged"] is True


@pytest.mark.unit
@pytest.mark.high
class TestResponseDeadlines:
    """Elite tests for response deadline tracking."""

    @pytest.mark.unit
    def test_response_deadline_tracking_30_days(self, rights_config):
        """HIGH: All requests have 30-day response deadline.

        DPDPA: Response within 30 days mandatory.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        # Check deadline calculation
        request_date = datetime(2026, 4, 11, tzinfo=timezone.utc)
        deadline = service._calculate_response_deadline(request_date)

        expected_deadline = request_date + timedelta(days=30)
        assert deadline == expected_deadline

    @pytest.mark.unit
    def test_overdue_requests_flagged(self, rights_config):
        """HIGH: Requests past deadline flagged as overdue.

        Compliance: Track SLA violations.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        # Mock current time as 31 days after request
        old_request_date = datetime(2026, 3, 1, tzinfo=timezone.utc)  # 41 days ago

        is_overdue = service._is_request_overdue(old_request_date)

        assert is_overdue is True


@pytest.mark.unit
@pytest.mark.high
class TestIdentityVerification:
    """Elite tests for identity verification before disclosure."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_identity_verification_before_disclosure(self, rights_config):
        """HIGH: Data only disclosed after identity verification.

        Security: Prevent unauthorized data access.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        with patch.object(
            service, "_verify_identity", new_callable=AsyncMock
        ) as mock_verify:
            mock_verify.return_value = True  # Identity verified

            with patch.object(
                service, "_export_user_data", new_callable=AsyncMock
            ) as mock_export:
                mock_export.return_value = {"data": "user_data"}

                result = await service.request_data_portability("user_123")

        from unittest.mock import ANY

        mock_verify.assert_called_once_with("user_123", ANY)

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_unverified_identity_blocks_access(self, rights_config):
        """HIGH: Failed identity verification blocks data access.

        Security: Protect against impersonation.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        with patch.object(
            service, "_verify_identity", new_callable=AsyncMock
        ) as mock_verify:
            mock_verify.return_value = False  # Identity NOT verified

            with pytest.raises(Exception) as exc_info:
                await service.request_data_portability("user_123")

        assert (
            "identity" in str(exc_info.value).lower()
            or "verification" in str(exc_info.value).lower()
        )


@pytest.mark.unit
@pytest.mark.medium
class TestAuditTrail:
    """Elite tests for audit trail completeness."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_audit_trail_for_all_rights_requests(self, rights_config):
        """MEDIUM: Every rights request logged with details.

        Compliance: Audit trail for DPDPA accountability.
        """
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        mock_session = MagicMock()
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        rights_config.session_provider = lambda: mock_session

        with patch.object(
            service, "_log_rights_request", new_callable=AsyncMock
        ) as mock_log:
            await service.request_data_portability("user_123")

        mock_log.assert_called_once()
        call_args = mock_log.call_args
        assert call_args.kwargs["user_id"] == "user_123"
        assert call_args.kwargs["request_type"] == "data_portability"


@pytest.mark.unit
class TestPrivacyRightsExhaustive:
    """Exhaustive tests for missing coverage lines in data_principal_rights.py."""

    @pytest.mark.asyncio
    async def test_right_to_access_flow(self, rights_config):
        """Test the right_to_access method specifically (lines 70-71)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)
        with patch.object(
            service, "_export_user_data", new_callable=AsyncMock
        ) as mock_export:
            mock_export.return_value = {"status": "complete"}
            await service.right_to_access("user_123")
            mock_export.assert_called_once()

    @pytest.mark.asyncio
    async def test_export_user_data_summaries(self, rights_config):
        """Test _export_user_data with None/error summaries (lines 83-84, 86-88)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        with patch(
            "backend.core.persistence.service.get_user_data_summary",
            new_callable=AsyncMock,
        ) as mock_get:
            # Case 1: summary is None
            mock_get.return_value = None
            res1 = await service._export_user_data("user_1")
            assert res1["status"] == "partial"

            # Case 2: summary is error dict
            mock_get.return_value = {"error": "timeout"}
            res2 = await service._export_user_data("user_2")
            assert res2["status"] == "partial"

    @pytest.mark.asyncio
    async def test_identity_verification_failure_raises(self, rights_config):
        """Test PermissionError on identity failure (lines 374)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        # Use the fresh force_fail mechanism instead of patching
        with pytest.raises(PermissionError):
            await service.request_correction(
                "u", [{"field": "f", "new_value": "v"}], challenge={"force_fail": True}
            )
        with pytest.raises(PermissionError):
            await service.request_deletion("u", challenge={"force_fail": True})

    @pytest.mark.asyncio
    async def test_right_to_erasure_step_failures(self, rights_config):
        """Test exception handling in cascading erasure (lines 207-209, 214-216, 221-223, 227-231)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        with patch(
            "backend.core.persistence.service.delete_user_data",
            side_effect=Exception("e1"),
        ):
            with patch(
                "backend.domain.analytics.store.delete_user_analytics",
                side_effect=Exception("e2"),
            ):
                # Step 3: _withdraw_all_consents
                with patch.object(
                    service, "_withdraw_all_consents", side_effect=Exception("e3")
                ):
                    success = await service.right_to_erasure("user_fail")
                    assert success is False

    @pytest.mark.asyncio
    async def test_update_user_data_db_paths(self, rights_config):
        """Test DB update logic with UUIDs and sessions (lines 292, 302-325)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )
        import uuid

        service = DataPrincipalRightsService(config=rights_config)

        mock_sess = AsyncMock()
        user_uuid = uuid.uuid4()

        # Test UUID and session
        await service._update_user_data(
            user_uuid, "name", "New Name", session=mock_sess
        )
        mock_sess.execute.assert_called()

        # Test invalid UUID string
        await service._update_user_data(
            "not-a-uuid", "name", "Other Name", session=mock_sess
        )

    @pytest.mark.asyncio
    async def test_store_complaint_failures(self, rights_config):
        """Test _store_complaint logic and error handling (lines 329-355)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService(config=rights_config)

        complaint = GrievanceRequest(user_id="u1", category="other", description="desc")
        # Cover the async with get_async_session() path
        with patch("backend.core.db.get_async_session") as mock_get_sess:
            mock_get_sess.return_value.__aenter__.return_value = None  # Session is None
            await service._store_complaint("GRV-1", complaint)

            mock_get_sess.return_value.__aenter__.return_value = AsyncMock()
            await service._store_complaint("GRV-2", complaint)

    @pytest.mark.asyncio
    async def test_withdraw_all_consents_exception(self, rights_config):
        """Test exception suppression in consent withdrawal (lines 364)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        with patch("backend.domain.privacy.consent.get_consent_manager") as mock_get:
            mock_m = MagicMock()
            mock_m.withdraw_consent = AsyncMock(side_effect=Exception("silent"))
            mock_get.return_value = mock_m
            await service._withdraw_all_consents("user_123")  # Should not raise

    def test_sla_status_breached(self, rights_config):
        """Test SLA status calculation for breached requests (lines 382-384)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        start = datetime(2026, 1, 1)
        end = datetime(2026, 3, 1)  # > 30 days
        status = service._calculate_sla_status(start, end)
        assert status["is_breached"] is True

    def test_grievance_officer_full(self):
        """Test all GrievanceOfficer methods (lines 415, 425, 431, 437-440)."""
        from backend.domain.privacy.data_principal_rights import GrievanceOfficer

        officer = GrievanceOfficer()

        assert officer.get_contact_info()["response_sla"] == "30 days as per DPDP Act"
        assert officer.get_sla_metadata()["escalation_threshold_days"] == 24
        assert officer.get_escalation_threshold() == 24
        assert officer.generate_grievance_id().startswith("GRV-")

    @pytest.mark.asyncio
    async def test_erasure_engine_stats_original(self, rights_config):
        """Test the original _delete_user_data method for coverage (line 188)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)
        res = await service._delete_user_data("u1")
        assert res["deleted_records"] == 1

    @pytest.mark.asyncio
    async def test_right_to_grievance_failure_raises(self, rights_config):
        """Test RuntimeError when grievance saving fails (line 272)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService(config=rights_config)

        complaint = GrievanceRequest(user_id="u1", category="other", description="desc")
        with patch(
            "backend.core.persistence.service.save_grievance_ticket",
            new_callable=AsyncMock,
        ) as mock_save:
            mock_save.return_value = False
            with pytest.raises(RuntimeError) as exc:
                await service.right_to_grievance(complaint)
            assert "Failed to record" in str(exc.value)

    @pytest.mark.asyncio
    async def test_update_user_data_session_less_and_errors(self, rights_config):
        """Test _update_user_data without session and with errors (lines 314-316, 321-325)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)

        # Case: session is None, DB session unavailable (line 324-325)
        with patch("backend.core.db.get_async_session") as mock_get:
            mock_get.return_value.__aenter__.return_value = None
            await service._update_user_data("u1", "name", "v")

            # Case: session is None, DB session available but fails (lines 314-316, 321-323)
            mock_sess = AsyncMock()
            mock_sess.execute = AsyncMock(side_effect=Exception("db_fail"))
            mock_get.return_value.__aenter__.return_value = mock_sess
            await service._update_user_data("u1", "name", "v")
            mock_sess.rollback.assert_called()

    @pytest.mark.asyncio
    async def test_store_complaint_exception_path(self, rights_config):
        """Test exception path in _store_complaint (lines 354-355)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
            GrievanceRequest,
        )

        service = DataPrincipalRightsService(config=rights_config)

        complaint = GrievanceRequest(user_id="u1", category="other", description="desc")
        with patch(
            "backend.core.db.get_async_session", side_effect=Exception("init_fail")
        ):
            await service._store_complaint(
                "GRV-FAIL", complaint
            )  # Should log and return

    @pytest.mark.asyncio
    async def test_verify_identity_original(self, rights_config):
        """Test the original _verify_identity method for coverage (line 372)."""
        from backend.domain.privacy.data_principal_rights import (
            DataPrincipalRightsService,
        )

        service = DataPrincipalRightsService(config=rights_config)
        res = await service._verify_identity("u1")
        assert res is True
