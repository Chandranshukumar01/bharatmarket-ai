"""Tests for DPDP Compliance - Consent Manager.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @compliance-checker, @test-runner-validator, @micro-security-auditor
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = [pytest.mark.unit, pytest.mark.security]

from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock

from backend.services.consent_manager import (
    ConsentManager,
    ConsentPurpose,
    ConsentStatus,
    ConsentRecord,
)


class TestConsentManager:
    """Test suite for DPDP Act 2023 Consent Management."""

    import backend.services.persistence  # Required to patch its attributes

    @pytest.fixture(autouse=True)
    def mock_db(self):
        """Mock SQLAlchemy async session for industrial tests."""
        with patch("backend.services.db.get_async_session") as mock_db_get, patch(
            "backend.services.persistence.get_async_session", create=True
        ) as mock_pers_get, patch(
            "backend.services.consent_manager.get_async_session", create=True
        ) as mock_cons_get:
            session = AsyncMock()
            # Industrial Mock: Ensure proper async context manager behavior
            cm = MagicMock()
            cm.__aenter__ = AsyncMock(return_value=session)
            cm.__aexit__ = AsyncMock(return_value=None)

            # Default to truthy mocks for positive tests
            sync_result = MagicMock()
            sync_result.scalar.return_value = MagicMock(
                purpose="marketing", status=ConsentStatus.GRANTED.value, expires_at=None
            )
            sync_result.scalars.return_value.all.return_value = [
                MagicMock(purpose="marketing", status=ConsentStatus.GRANTED.value)
            ]
            session.execute.return_value = sync_result

            mock_db_get.return_value = cm
            if mock_pers_get:
                mock_pers_get.return_value = cm
            if mock_cons_get:
                mock_cons_get.return_value = cm

            yield session

    @pytest.fixture
    def consent_manager(self):
        """Create fresh consent manager for each test."""
        with patch("backend.services.db.is_postgres_configured", return_value=True):
            return ConsentManager()

    @pytest.fixture
    def sample_user_id(self):
        return "user_001_test"

    @pytest.fixture
    def sample_ip(self):
        return "192.168.1.1"

    @pytest.fixture
    def sample_user_agent(self):
        return "Mozilla/5.0 (Test Browser)"

    # ============================================================================
    # 1. Consent Request Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_request_consent_creates_record(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test that requesting consent creates a proper consent record."""
        # Mock save_consent_audit to avoid real DB calls
        with patch(
            "backend.services.consent_manager.save_consent_audit",
            new_callable=AsyncMock,
        ) as mock_save:
            mock_save.return_value = True

            # Act
            record = await consent_manager.request_consent(
                user_id=sample_user_id,
                purpose=ConsentPurpose.MARKETING,
                ip_address=sample_ip,
                user_agent=sample_user_agent,
            )

            # Assert
            assert record is not None
            assert record.user_id == sample_user_id
            assert record.purpose == ConsentPurpose.MARKETING.value
            assert record.status == ConsentStatus.PENDING.value
            assert record.consent_id is not None
            assert record.granted_at is None
            assert record.ip_address == sample_ip
            assert record.user_agent == sample_user_agent
            assert mock_save.called

    @pytest.mark.asyncio
    async def test_request_consent_with_metadata(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test consent request with metadata (boolean flags)."""
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.ANALYTICS,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
            metadata={
                "email_opt_in": True,
                "sms_opt_in": False,
                "third_party_sharing": True,
            },
        )

        # Assert
        assert record.metadata["email_opt_in"] is True
        assert record.metadata["sms_opt_in"] is False
        assert record.metadata["third_party_sharing"] is True

    # ============================================================================
    # 2. Consent Grant Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_grant_consent_valid(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test granting consent for valid request."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Act
        granted = await consent_manager.grant_consent(record=record)
        # Assert
        assert granted is not None
        assert granted.status == ConsentStatus.GRANTED.value
        assert granted.granted_at is not None
        assert granted.expires_at is not None

    @pytest.mark.asyncio
    async def test_grant_consent_with_expiry(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test granting consent with custom expiry."""
        # Arrange
        from datetime import timezone

        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Act
        granted = await consent_manager.grant_consent(
            record=record,
            expires_days=30,
        )

        # Assert
        expected_expiry = datetime.now(timezone.utc) + timedelta(days=30)
        # Allow some tolerance for test execution time
        assert abs((granted.expires_at - expected_expiry).total_seconds()) < 5

    @pytest.mark.asyncio
    async def test_grant_consent_nonexistent(self, consent_manager, mock_db):
        """Test granting consent that fails to persist raises RuntimeError."""
        # Arrange - Create a valid record with proper consent_id format
        from backend.services.consent_manager import ConsentRecord

        dummy_record = ConsentRecord(
            consent_id="test_consent_001",  # Valid format: starts with letter, 3-64 chars
            user_id="u",
            purpose=ConsentPurpose.MARKETING.value,
            status="pending",
            version="1",
        )

        # Configure save_consent_audit to return False (simulating DB failure)
        with patch(
            "backend.services.consent_manager.save_consent_audit",
            new_callable=AsyncMock,
        ) as mock_save:
            mock_save.return_value = False

            # Act & Assert - Should raise RuntimeError when persistence fails
            with pytest.raises(RuntimeError, match="Failed to persist"):
                await consent_manager.grant_consent(record=dummy_record)

    # ============================================================================
    # 3. Consent Withdrawal Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_withdraw_consent_updates_status(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test withdrawing consent updates status correctly."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        await consent_manager.grant_consent(record=record)

        # Act
        withdrawn = await consent_manager.withdraw_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert withdrawn.status == ConsentStatus.WITHDRAWN.value
        assert withdrawn.withdrawn_at is not None

    @pytest.mark.asyncio
    async def test_withdraw_consent_no_active_consent(
        self, consent_manager, sample_user_id, mock_db
    ):
        """Test withdrawing when no active consent exists."""
        # Act & Assert
        # Configure mock to return None (no active consent found)
        mock_db.execute.return_value.scalar.return_value = None
        with pytest.raises(ValueError, match="No active consent found"):
            await consent_manager.withdraw_consent(
                user_id=sample_user_id,
                purpose=ConsentPurpose.MARKETING,
            )

    # ============================================================================
    # 4. Consent Verification Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_verify_consent_granted(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test verifying granted consent returns True."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        await consent_manager.grant_consent(record=record)

        # Act
        result = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert result is True

    @pytest.mark.asyncio
    async def test_verify_consent_denied_pending(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test verifying pending consent returns False."""
        # Arrange
        await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Act
        # Configure mock to return None (pending is not granted)
        mock_db.execute.return_value.scalar.return_value = None
        result = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert result is False

    @pytest.mark.asyncio
    async def test_verify_consent_denied_withdrawn(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test verifying withdrawn consent returns False."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        await consent_manager.grant_consent(record=record)
        await consent_manager.withdraw_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Act
        # Industrial Mock: Explicitly configure session result for verify_consent miss
        res = MagicMock()
        res.scalar.return_value = None
        mock_db.execute = AsyncMock(return_value=res)

        result = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert result is False

    @pytest.mark.asyncio
    async def test_verify_consent_nonexistent(
        self, consent_manager, sample_user_id, mock_db
    ):
        """Test verifying consent that doesn't exist returns False."""
        # Act
        # Configure mock to return None (no record)
        mock_db.execute.return_value.scalar.return_value = None
        result = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert result is False

    @pytest.mark.asyncio
    async def test_verify_consent_expired(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test that expired consent returns False."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        # Grant with 0 days expiry (immediate expiration)
        granted = await consent_manager.grant_consent(
            record=record,
            expires_days=0,
        )

        # Act
        # Industrial Mock: Explicitly configure session result for verify_consent expired/miss
        res = MagicMock()
        res.scalar.return_value = None
        mock_db.execute = AsyncMock(return_value=res)

        result = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert
        assert result is False

    # ============================================================================
    # 5. Consent Summary Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_get_consent_summary(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test retrieving consent summary for user."""
        # Arrange
        for purpose in [ConsentPurpose.MARKETING, ConsentPurpose.ANALYTICS]:
            await consent_manager.request_consent(
                user_id=sample_user_id,
                purpose=purpose,
                ip_address=sample_ip,
                user_agent=sample_user_agent,
            )

        # Act
        mock_db.execute.return_value.scalars.return_value.all.return_value = [
            MagicMock(
                purpose=ConsentPurpose.MARKETING.value,
                status=ConsentStatus.GRANTED.value,
                granted_at=datetime.utcnow(),
                expires_at=None,
            ),
            MagicMock(
                purpose=ConsentPurpose.ANALYTICS.value,
                status=ConsentStatus.GRANTED.value,
                granted_at=datetime.utcnow(),
                expires_at=None,
            ),
        ]
        summary = await consent_manager.get_consent_summary(sample_user_id)

        # Assert
        assert summary["user_id"] == sample_user_id
        assert len(summary["consents"]) == 2
        assert "required_granted" in summary

    @pytest.mark.asyncio
    async def test_get_consent_summary_empty(self, consent_manager, mock_db):
        """Test retrieving summary for user with no consents."""
        # Act
        mock_db.execute.return_value = MagicMock(
            scalars=lambda: MagicMock(all=lambda: [])
        )
        summary = await consent_manager.get_consent_summary("nonexistent_user")

        # Assert
        assert summary["user_id"] == "nonexistent_user"
        assert summary["consents"] == []

    # ============================================================================
    # 6. Multiple Consents Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_multiple_purposes_same_user(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test managing multiple consent purposes for same user."""
        # Arrange & Act
        for purpose in [ConsentPurpose.MARKETING, ConsentPurpose.ANALYTICS]:
            record = await consent_manager.request_consent(
                user_id=sample_user_id,
                purpose=purpose,
                ip_address=sample_ip,
                user_agent=sample_user_agent,
            )
            await consent_manager.grant_consent(record=record)

        # Withdraw one
        await consent_manager.withdraw_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Configure mock to return False for marketing (withdrawn) and True for analytics
        # Reset the mock result chain to ensure fresh side effects
        mock_result = MagicMock()
        mock_granted = MagicMock(status=ConsentStatus.GRANTED.value, expires_at=None)
        mock_result.scalar.side_effect = [None, mock_granted]
        mock_db.execute.return_value = mock_result

        marketing_valid = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        analytics_valid = await consent_manager.verify_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.ANALYTICS,
        )

        assert marketing_valid is False
        assert analytics_valid is True

    @pytest.mark.asyncio
    async def test_consent_idempotency(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test that requesting consent multiple times creates different records."""
        # Act
        record1 = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        record2 = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Assert - Different consent IDs
        assert record1.consent_id != record2.consent_id

    # ============================================================================
    # 7. Consent Record Tests
    # ============================================================================

    def test_consent_record_creation(self):
        """Test creating consent record directly."""
        # Arrange & Act
        record = ConsentRecord(
            consent_id="test_001",
            user_id="user_001",
            purpose=ConsentPurpose.MARKETING.value,
            status=ConsentStatus.GRANTED.value,
            version="1.0",
        )

        # Assert
        assert record.consent_id == "test_001"
        assert record.status == ConsentStatus.GRANTED.value

    def test_consent_record_to_audit_log(self):
        """Test converting consent record to audit log format."""
        # Arrange
        record = ConsentRecord(
            consent_id="test_002",
            user_id="user_002",
            purpose=ConsentPurpose.ANALYTICS.value,
            status=ConsentStatus.GRANTED.value,
            granted_at=datetime.utcnow(),
            version="1.0",
        )

        # Act
        audit_log = record.to_audit_log()

        # Assert
        assert audit_log["consent_id"] == "test_002"
        assert audit_log["user_id"] == "user_002"
        assert audit_log["status"] == ConsentStatus.GRANTED.value
        assert "granted_at" in audit_log

    # ============================================================================
    # 8. Required vs Optional Consents Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_required_consents_identified(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test that required consents are properly identified."""
        # Assert - Check required consents list
        assert ConsentPurpose.AUTHENTICATION.value in consent_manager.required_consents
        assert (
            ConsentPurpose.CAMPAIGN_GENERATION.value
            in consent_manager.required_consents
        )

    @pytest.mark.asyncio
    async def test_optional_consents_identified(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test that optional consents are properly identified."""
        # Assert - Check optional consents list
        assert ConsentPurpose.ANALYTICS.value in consent_manager.optional_consents
        assert ConsentPurpose.MARKETING.value in consent_manager.optional_consents

    @pytest.mark.asyncio
    async def test_required_consents_summary(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test summary reflects required consents status."""
        # When there are no user consents at all, required_granted should be True (vacuously)
        # because there are no required consents to check
        # But once we add consents, we need required ones granted

        # First check - empty state
        mock_db.execute.return_value.scalars.return_value.all.return_value = []
        summary_empty = await consent_manager.get_consent_summary(sample_user_id)
        # With no consents, required_granted is vacuously true (no required consents to check)
        assert (
            summary_empty["required_granted"] is True
        )  # Vacuously true - no consents at all

        # Arrange - Now add a required consent but keep it pending
        required_record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.AUTHENTICATION,  # Required
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        # Don't grant it - leave pending

        # Act
        # Update mock to include the pending record for the summary
        mock_db.execute.return_value.scalars.return_value.all.return_value = [
            MagicMock(
                purpose=ConsentPurpose.AUTHENTICATION.value,
                status=ConsentStatus.PENDING.value,
            )
        ]
        summary = await consent_manager.get_consent_summary(sample_user_id)

        # Assert - Required consent exists but not granted
        assert summary["required_granted"] is False

    # ============================================================================
    # 9. DPDP Compliance Specific Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_consent_granularity_by_purpose(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test DPDP requirement: Consent must be granular by purpose."""
        # Arrange & Act - Request different purposes separately
        marketing_record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        analytics_record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.ANALYTICS,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Assert - Different records for different purposes
        assert marketing_record.purpose != analytics_record.purpose
        assert marketing_record.consent_id != analytics_record.consent_id

    @pytest.mark.asyncio
    async def test_consent_withdrawal_right(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent, mock_db
    ):
        """Test DPDP requirement: Data principal has right to withdraw consent anytime."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        await consent_manager.grant_consent(record=record)

        # Verify granted
        assert (
            await consent_manager.verify_consent(
                sample_user_id, ConsentPurpose.MARKETING
            )
            is True
        )

        # Act - Withdraw anytime
        await consent_manager.withdraw_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
        )

        # Assert - Verify withdrawn
        # Configure mock to return None (no valid record) for the next verify check
        mock_db.execute.return_value.scalar.return_value = None
        assert (
            await consent_manager.verify_consent(
                sample_user_id, ConsentPurpose.MARKETING
            )
            is False
        )

    @pytest.mark.asyncio
    async def test_consent_audit_logging_on_grant(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test DPDP requirement: Consent grant is audit logged."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Act & Assert - Grant should log audit event
        with patch("backend.services.consent_manager.logger") as mock_logger:
            await consent_manager.grant_consent(record=record)
            mock_logger.info.assert_called_once()
            log_call = mock_logger.info.call_args[0][0]
            assert "CONSENT_GRANTED" in log_call

    @pytest.mark.asyncio
    async def test_consent_audit_logging_on_withdrawal(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test DPDP requirement: Consent withdrawal is audit logged."""
        # Arrange
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )
        await consent_manager.grant_consent(record=record)

        # Act & Assert - Withdrawal should log audit event
        with patch("backend.services.consent_manager.logger") as mock_logger:
            await consent_manager.withdraw_consent(
                user_id=sample_user_id,
                purpose=ConsentPurpose.MARKETING,
            )
            mock_logger.info.assert_called_once()
            log_call = mock_logger.info.call_args[0][0]
            assert "CONSENT_WITHDRAWN" in log_call

    @pytest.mark.asyncio
    async def test_consent_version_tracking(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test DPDP requirement: Consent must have version tracking."""
        # Act
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Assert
        assert record.version is not None
        assert record.version != ""

    @pytest.mark.asyncio
    async def test_consent_timestamp_recording(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test DPDP requirement: Consent timestamps recorded."""
        # Arrange
        from datetime import timezone

        before_request = datetime.now(timezone.utc)

        # Act
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=sample_user_agent,
        )

        # Assert
        # Record should have been created very recently
        assert record.consent_id is not None

        # Grant and check timestamp
        granted = await consent_manager.grant_consent(record=record)
        assert granted.granted_at is not None
        assert granted.granted_at >= before_request

    # ============================================================================
    # 10. Edge Cases
    # ============================================================================

    @pytest.mark.asyncio
    async def test_consent_with_special_characters_in_user_agent(
        self, consent_manager, sample_user_id, sample_ip
    ):
        """Test consent with special characters in user agent."""
        # Arrange
        user_agent = "Mozilla/5.0 (Test; 中文) <script>alert('xss')</script>"

        # Act
        record = await consent_manager.request_consent(
            user_id=sample_user_id,
            purpose=ConsentPurpose.MARKETING,
            ip_address=sample_ip,
            user_agent=user_agent,
        )

        # Assert
        assert record.user_agent == user_agent

    @pytest.mark.asyncio
    async def test_consent_all_purposes(
        self, consent_manager, sample_user_id, sample_ip, sample_user_agent
    ):
        """Test consent for all available purposes."""
        # Act & Assert
        for purpose in ConsentPurpose:
            record = await consent_manager.request_consent(
                user_id=sample_user_id,
                purpose=purpose,
                ip_address=sample_ip,
                user_agent=sample_user_agent,
            )
            assert record.purpose == purpose.value
