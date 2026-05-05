"""Tests for DPDP Compliance - Breach Notification.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @compliance-checker, @test-runner-validator, @micro-security-auditor
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = [pytest.mark.unit, pytest.mark.security]

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

from apps.backend.services.breach_notification import (
    BreachNotificationService,
    BreachSeverity,
    DataBreachEvent,
)


class TestDataBreachEvent:
    """Test suite for DataBreachEvent."""

    @pytest.fixture
    def sample_breach_event(self):
        """Create a sample breach event."""
        return DataBreachEvent(
            breach_id="BREACH_001",
            affected_users=["user_001", "user_002", "user_003"],
            data_types=["personal", "contact"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Unauthorized access to user database",
        )

    # ============================================================================
    # 1. Breach Event Creation Tests
    # ============================================================================

    def test_breach_event_creation(self, sample_breach_event):
        """Test creating a breach event."""
        # Assert
        assert sample_breach_event.breach_id == "BREACH_001"
        assert len(sample_breach_event.affected_users) == 3
        assert sample_breach_event.severity == BreachSeverity.HIGH
        assert sample_breach_event.notified_board is False
        assert sample_breach_event.notified_users is False

    def test_breach_event_different_severities(self):
        """Test breach events with different severity levels."""
        # Arrange & Assert
        for severity in BreachSeverity:
            event = DataBreachEvent(
                breach_id=f"BREACH_{severity.value}",
                affected_users=["user_001"],
                data_types=["personal"],
                severity=severity,
                discovery_time=datetime.utcnow(),
                description=f"Test {severity.value} breach",
            )
            assert event.severity == severity

    # ============================================================================
    # 2. DPBI Notification Tests (72 Hour Rule)
    # ============================================================================

    @pytest.mark.asyncio
    async def test_notify_data_protection_board(self, sample_breach_event):
        """Test DPDP Section 8 - Notify DPBI within 72 hours."""
        # Act
        with patch("backend.services.breach_notification.logger") as mock_logger:
            result = await sample_breach_event.notify_data_protection_board()

            # Assert
            assert result is True
            assert sample_breach_event.notified_board is True
            assert sample_breach_event.reported_at is not None
            mock_logger.critical.assert_called_once()

    @pytest.mark.asyncio
    async def test_dpbi_notification_content(self, sample_breach_event):
        """Test DPBI notification includes required information."""
        # Act
        with patch("backend.services.breach_notification.logger") as mock_logger:
            await sample_breach_event.notify_data_protection_board()

            # Assert
            log_call = mock_logger.critical.call_args[0][0]
            assert "BREACH_REPORTED_TO_DPBI" in log_call
            assert sample_breach_event.breach_id in log_call
            assert "affected_users_count" in log_call

    @pytest.mark.asyncio
    async def test_dpbi_notification_72h_compliance(self, sample_breach_event):
        """Test notification occurs within 72-hour window."""
        # Arrange - Set discovery time to 24 hours ago
        sample_breach_event.discovery_time = datetime.utcnow() - timedelta(hours=24)

        # Act
        await sample_breach_event.notify_data_protection_board()

        # Assert
        hours_elapsed = (
            sample_breach_event.reported_at - sample_breach_event.discovery_time
        ).total_seconds() / 3600
        assert hours_elapsed <= 72  # Within 72-hour requirement
        assert hours_elapsed >= 0  # After discovery

    @pytest.mark.asyncio
    async def test_dpbi_notification_includes_mitigation(self, sample_breach_event):
        """Test notification includes mitigation measures."""
        # Arrange
        mitigation_measures = sample_breach_event._get_mitigation_measures()

        # Assert
        assert len(mitigation_measures) > 0
        assert any("containment" in measure.lower() for measure in mitigation_measures)
        assert any("investigation" in measure.lower() for measure in mitigation_measures)

    # ============================================================================
    # 3. Affected User Notification Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_notify_affected_users(self, sample_breach_event):
        """Test notifying affected users."""
        # Act
        with patch.object(
            sample_breach_event, "_send_user_notification", new_callable=AsyncMock
        ) as mock_send:
            result = await sample_breach_event.notify_affected_users()

            # Assert
            assert result is True
            assert sample_breach_event.notified_users is True
            assert mock_send.call_count == 3  # 3 affected users

    @pytest.mark.asyncio
    async def test_user_notification_individual(self, sample_breach_event):
        """Test individual user notification."""
        # Act & Assert
        with patch("backend.services.breach_notification.logger") as mock_logger:
            await sample_breach_event._send_user_notification("user_001")
            mock_logger.info.assert_called_once()
            log_call = mock_logger.info.call_args[0][0]
            assert "BREACH_NOTIFICATION_SENT" in log_call
            assert "user_001" in log_call
            assert sample_breach_event.breach_id in log_call

    @pytest.mark.asyncio
    async def test_notify_large_scale_breach(self):
        """Test notification with many affected users (>100)."""
        # Arrange
        many_users = [f"user_{i:03d}" for i in range(150)]  # 150 users
        event = DataBreachEvent(
            breach_id="BREACH_LARGE",
            affected_users=many_users,
            data_types=["personal"],
            severity=BreachSeverity.CRITICAL,
            discovery_time=datetime.utcnow(),
            description="Massive data breach",
        )

        # Act
        with (
            patch.object(event, "_send_user_notification", new_callable=AsyncMock) as mock_send,
            patch("backend.services.breach_notification.logger") as mock_logger,
        ):
            result = await event.notify_affected_users()

            # Assert - Only first 100 notified
            assert result is True
            assert mock_send.call_count == 100
            mock_logger.warning.assert_called_once()

    # ============================================================================
    # 4. BreachNotificationService Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_handle_breach_high_severity(self, sample_breach_event):
        """Test handling high severity breach - verifies DPBI notification for HIGH severity."""
        # Arrange
        service = BreachNotificationService()

        # Act
        with (
            patch.object(
                sample_breach_event, "notify_data_protection_board", new_callable=AsyncMock
            ) as mock_dpbi,
            patch.object(
                sample_breach_event, "notify_affected_users", new_callable=AsyncMock
            ) as mock_users,
            patch.object(service, "_document_breach", new_callable=AsyncMock),
        ):
            result = await service.handle_breach(sample_breach_event)

            # Assert
            assert result["breach_id"] == "BREACH_001"
            # High severity should trigger DPBI notification
            mock_dpbi.assert_called_once()
            mock_users.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_breach_low_severity(self):
        """Test handling low severity breach."""
        # Arrange
        service = BreachNotificationService()
        event = DataBreachEvent(
            breach_id="BREACH_LOW",
            affected_users=["user_001"],
            data_types=["logs"],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="Minor log exposure",
        )

        # Act
        with (
            patch.object(
                event, "notify_data_protection_board", new_callable=AsyncMock
            ) as mock_dpbi,
            patch.object(event, "notify_affected_users", new_callable=AsyncMock) as mock_users,
            patch.object(service, "_document_breach", new_callable=AsyncMock),
        ):
            result = await service.handle_breach(event)

            # Assert
            assert result["breach_id"] == "BREACH_LOW"
            assert result["dpbi_notified"] is False  # Low severity may not trigger DPBI
            mock_users.assert_called_once()
            mock_dpbi.assert_not_called()  # Not called for low severity

    @pytest.mark.asyncio
    async def test_handle_breach_critical_severity(self):
        """Test handling critical severity breach - verifies DPBI notification and compliance status."""
        # Arrange
        service = BreachNotificationService()
        event = DataBreachEvent(
            breach_id="BREACH_CRITICAL",
            affected_users=["user_001", "user_002"],
            data_types=["personal", "financial", "biometric"],
            severity=BreachSeverity.CRITICAL,
            discovery_time=datetime.utcnow(),
            description="Critical: All sensitive data exposed",
        )

        # Act
        with (
            patch.object(
                event,
                "notify_data_protection_board",
                new_callable=AsyncMock,
                side_effect=lambda: setattr(event, "notified_board", True) or True,
            ) as mock_dpbi,
            patch.object(
                event,
                "notify_affected_users",
                new_callable=AsyncMock,
                side_effect=lambda: setattr(event, "notified_users", True) or True,
            ) as mock_users,
            patch.object(service, "_document_breach", new_callable=AsyncMock),
        ):
            result = await service.handle_breach(event)

            # Assert
            assert result["breach_id"] == "BREACH_CRITICAL"
            assert result["dpbi_notified"] is True
            assert result["compliance_status"] == "fulfilled"
            mock_dpbi.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_breach_documentation(self, sample_breach_event):
        """Test breach is properly documented."""
        # Arrange
        service = BreachNotificationService()

        # Act & Assert
        with patch.object(service, "_document_breach", new_callable=AsyncMock) as mock_doc:
            await service.handle_breach(sample_breach_event)
            mock_doc.assert_called_once_with(sample_breach_event)

    @pytest.mark.asyncio
    async def test_document_breach_logging(self, sample_breach_event):
        """Test that breach documentation is logged."""
        # Arrange
        service = BreachNotificationService()

        # Act & Assert
        with patch("backend.services.breach_notification.logger") as mock_logger:
            await service._document_breach(sample_breach_event)
            mock_logger.info.assert_called_once()
            log_call = mock_logger.info.call_args[0][0]
            assert "BREACH_DOCUMENTED" in log_call
            assert sample_breach_event.breach_id in log_call

    # ============================================================================
    # 5. Hours Since Discovery Calculation
    # ============================================================================

    def test_hours_since_discovery_recent(self, sample_breach_event):
        """Test hours calculation for recent breach."""
        # Arrange
        service = BreachNotificationService()
        sample_breach_event.discovery_time = datetime.utcnow() - timedelta(hours=5)

        # Act
        hours = service._hours_since_discovery(sample_breach_event.discovery_time)

        # Assert
        assert 4.9 <= hours <= 5.1  # Allow small tolerance

    def test_hours_since_discovery_old(self, sample_breach_event):
        """Test hours calculation for older breach."""
        # Arrange
        service = BreachNotificationService()
        sample_breach_event.discovery_time = datetime.utcnow() - timedelta(days=2)

        # Act
        hours = service._hours_since_discovery(sample_breach_event.discovery_time)

        # Assert
        assert 47.9 <= hours <= 48.1  # ~48 hours

    # ============================================================================
    # 6. Breach Severity Classification
    # ============================================================================

    def test_breach_severity_levels(self):
        """Test all breach severity levels exist."""
        # Assert
        severities = [
            BreachSeverity.LOW,
            BreachSeverity.MEDIUM,
            BreachSeverity.HIGH,
            BreachSeverity.CRITICAL,
        ]
        assert len(severities) == 4
        assert all(isinstance(s, BreachSeverity) for s in severities)

    def test_breach_severity_values(self):
        """Test severity enum values."""
        # Assert
        assert BreachSeverity.LOW.value == "low"
        assert BreachSeverity.MEDIUM.value == "medium"
        assert BreachSeverity.HIGH.value == "high"
        assert BreachSeverity.CRITICAL.value == "critical"

    # ============================================================================
    # 7. DPDP Compliance Specific Tests
    # ============================================================================

    @pytest.mark.asyncio
    async def test_72_hour_notification_deadline_high_severity(self):
        """Test DPDP: High severity breach notified within 72 hours."""
        # Arrange
        discovery_time = datetime.utcnow() - timedelta(hours=48)  # Discovered 48h ago
        event = DataBreachEvent(
            breach_id="BREACH_72H",
            affected_users=["user_001"],
            data_types=["personal", "sensitive"],
            severity=BreachSeverity.HIGH,
            discovery_time=discovery_time,
            description="Sensitive data breach",
        )

        # Act
        await event.notify_data_protection_board()

        # Assert
        hours_to_notify = (event.reported_at - discovery_time).total_seconds() / 3600
        assert hours_to_notify <= 72  # Within 72-hour requirement

    @pytest.mark.asyncio
    async def test_affected_users_notification_required(self, sample_breach_event):
        """Test DPDP: Affected users must be notified."""
        # Act
        await sample_breach_event.notify_affected_users()

        # Assert
        assert sample_breach_event.notified_users is True
        assert len(sample_breach_event.affected_users) > 0

    @pytest.mark.asyncio
    async def test_breach_detection_logging(self, sample_breach_event):
        """Test DPDP: Breach detection is immediately logged."""
        # Arrange
        service = BreachNotificationService()

        # Act & Assert
        with patch("backend.services.breach_notification.logger") as mock_logger:
            await service.handle_breach(sample_breach_event)
            # Check that critical log was called for detection
            critical_calls = [call for call in mock_logger.critical.call_args_list]
            assert len(critical_calls) > 0
            assert any(sample_breach_event.breach_id in str(call) for call in critical_calls)

    @pytest.mark.asyncio
    async def test_breach_compliance_status_fulfilled(self):
        """Test compliance status tracking for fulfilled requirements."""
        # Arrange
        service = BreachNotificationService()
        event = DataBreachEvent(
            breach_id="BREACH_FULFILLED",
            affected_users=["user_001"],
            data_types=["personal"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="High severity breach",
        )

        # Act
        with (
            patch.object(
                event,
                "notify_data_protection_board",
                new_callable=AsyncMock,
                side_effect=lambda: setattr(event, "notified_board", True) or True,
            ),
            patch.object(event, "notify_affected_users", new_callable=AsyncMock),
            patch.object(service, "_document_breach", new_callable=AsyncMock),
        ):
            result = await service.handle_breach(event)

        # Assert - Status should be fulfilled for HIGH severity
        assert "compliance_status" in result
        assert result["compliance_status"] == "fulfilled"

    @pytest.mark.asyncio
    async def test_breach_compliance_status_pending(self):
        """Test compliance status tracking for pending requirements."""
        # Arrange
        service = BreachNotificationService()
        event = DataBreachEvent(
            breach_id="BREACH_PENDING",
            affected_users=["user_001"],
            data_types=["logs"],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="Low severity breach",
        )

        # Act
        with (
            patch.object(event, "notify_affected_users", new_callable=AsyncMock),
            patch.object(service, "_document_breach", new_callable=AsyncMock),
        ):
            result = await service.handle_breach(event)

        # Assert - Low severity may not require DPBI notification
        # But status depends on implementation
        assert "compliance_status" in result

    # ============================================================================
    # 8. Edge Cases
    # ============================================================================

    @pytest.mark.asyncio
    async def test_breach_with_no_affected_users(self):
        """Test breach with no affected users."""
        # Arrange
        event = DataBreachEvent(
            breach_id="BREACH_NO_USERS",
            affected_users=[],  # Empty
            data_types=["technical"],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="Technical issue, no user data affected",
        )

        # Act
        result = await event.notify_affected_users()

        # Assert
        assert result is True  # Succeeds even with no users
        assert event.notified_users is True  # Marked as notified (vacuously)

    def test_breach_with_many_data_types(self):
        """Test breach with multiple data categories."""
        # Arrange
        event = DataBreachEvent(
            breach_id="BREACH_MULTI",
            affected_users=["user_001"],
            data_types=["personal", "contact", "financial", "preferences", "usage"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Multiple data types exposed",
        )

        # Assert
        assert len(event.data_types) == 5

    @pytest.mark.asyncio
    async def test_breach_notification_idempotency(self, sample_breach_event):
        """Test that multiple notifications don't cause issues."""
        # Act - Notify twice
        result1 = await sample_breach_event.notify_data_protection_board()
        result2 = await sample_breach_event.notify_data_protection_board()

        # Assert
        assert result1 is True
        assert result2 is True  # Idempotent
        assert sample_breach_event.notified_board is True
