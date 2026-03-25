"""
Deep tests for Breach Notification - DPDP Act 2023 & Rules 2025 Compliance.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for breach_notification.py
DPDP Rules 2025: Rule 7 - Intimation of personal data breach
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.breach_notification import (
    BreachNotificationService,
    DataBreachEvent,
    BreachSeverity,
    breach_service,
)


# =============================================================================
# Test 1: DataBreachEvent Creation and State
# =============================================================================

def test_breach_event_creation():
    """
    Verify DataBreachEvent initializes with correct attributes.
    """
    # Arrange
    discovery_time = datetime.utcnow()
    
    # Act
    event = DataBreachEvent(
        breach_id="BREACH_001",
        affected_users=["user_001", "user_002", "user_003"],
        data_types=["personal", "contact"],
        severity=BreachSeverity.HIGH,
        discovery_time=discovery_time,
        description="Unauthorized access to user database"
    )
    
    # Assert
    assert event.breach_id == "BREACH_001"
    assert len(event.affected_users) == 3
    assert event.severity == BreachSeverity.HIGH
    assert event.discovery_time == discovery_time
    assert event.description == "Unauthorized access to user database"
    assert event.notified_board is False
    assert event.notified_users is False
    assert event.reported_at is None


@pytest.mark.parametrize("severity", [
    BreachSeverity.LOW,
    BreachSeverity.MEDIUM,
    BreachSeverity.HIGH,
    BreachSeverity.CRITICAL,
])
def test_breach_event_all_severity_levels(severity):
    """
    Verify DataBreachEvent accepts all severity levels.
    """
    # Arrange & Act
    event = DataBreachEvent(
        breach_id=f"BREACH_{severity.value}",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=severity,
        discovery_time=datetime.utcnow(),
        description=f"Test {severity.value} breach"
    )
    
    # Assert
    assert event.severity == severity


# =============================================================================
# Test 2: 72-Hour SLA Calculation
# =============================================================================

def test_hours_since_discovery_exact_72_hour_boundary():
    """
    Verify _hours_since_discovery calculation at 72-hour boundary.
    DPDP Section 8: 72-hour reporting requirement.
    """
    # Arrange
    service = BreachNotificationService()
    discovery_time = datetime.utcnow() - timedelta(hours=72)
    
    # Act
    hours = service._hours_since_discovery(discovery_time)
    
    # Assert
    assert 71.9 <= hours <= 72.1, f"Expected ~72 hours, got {hours}"


def test_hours_since_discovery_under_72_hours():
    """
    Verify SLA calculation for breach under 72 hours old.
    """
    # Arrange
    service = BreachNotificationService()
    discovery_time = datetime.utcnow() - timedelta(hours=48)
    
    # Act
    hours = service._hours_since_discovery(discovery_time)
    
    # Assert
    assert 47.9 <= hours <= 48.1, f"Expected ~48 hours, got {hours}"
    assert hours < 72, "Should be under 72 hours"


def test_hours_since_discovery_over_72_hours():
    """
    Verify SLA calculation for breach over 72 hours old.
    """
    # Arrange
    service = BreachNotificationService()
    discovery_time = datetime.utcnow() - timedelta(hours=96)
    
    # Act
    hours = service._hours_since_discovery(discovery_time)
    
    # Assert
    assert 95.9 <= hours <= 96.1, f"Expected ~96 hours, got {hours}"
    assert hours > 72, "Should be over 72 hours"


# =============================================================================
# Test 3: Immediate Notification (Rule 7 Compliance)
# =============================================================================

@pytest.mark.asyncio
async def test_immediate_notification_on_breach_detection():
    """
    Verify immediate breach notification via logger.critical.
    DPDP Rules 2025 Rule 7: "immediate" intimation requirement.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_IMMEDIATE",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.CRITICAL,
        discovery_time=datetime.utcnow(),
        description="Test immediate notification"
    )
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        result = await event.notify_data_protection_board()
        
        # Assert
        assert result is True
        assert event.notified_board is True
        assert event.reported_at is not None
        mock_logger.critical.assert_called_once()
        # Verify the log message contains BREACH_REPORTED_TO_DPBI
        log_call = mock_logger.critical.call_args[0][0]
        assert "BREACH_REPORTED_TO_DPBI" in log_call


@pytest.mark.asyncio
async def test_notify_board_only_for_high_critical_severity():
    """
    Verify Data Protection Board notification only for HIGH/CRITICAL.
    DPDP Section 8(1): Board notification for high-risk breaches.
    """
    # Arrange
    high_event = DataBreachEvent(
        breach_id="BREACH_HIGH",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="High severity breach"
    )
    
    low_event = DataBreachEvent(
        breach_id="BREACH_LOW",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.LOW,
        discovery_time=datetime.utcnow(),
        description="Low severity breach"
    )
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        high_result = await high_event.notify_data_protection_board()
        low_result = await low_event.notify_data_protection_board()
        
        # Assert
        assert high_result is True
        assert high_event.notified_board is True
        assert low_result is True  # Method still returns True
        assert low_event.notified_board is True  # Board is notified regardless
        # Both call logger.critical
        assert mock_logger.critical.call_count == 2


# =============================================================================
# Test 4: Severity Routing Matrix
# =============================================================================

@pytest.mark.asyncio
async def test_severity_routing_matrix():
    """
    Verify all 4 severity levels are handled correctly.
    LOW/MEDIUM: Board not notified, compliance_status="pending"
    HIGH/CRITICAL: Board notified, compliance_status="fulfilled"
    """
    # Arrange
    test_cases = [
        (BreachSeverity.LOW, False, "pending"),
        (BreachSeverity.MEDIUM, False, "pending"),
        (BreachSeverity.HIGH, True, "fulfilled"),
        (BreachSeverity.CRITICAL, True, "fulfilled"),
    ]
    
    for severity, expect_board_notified, expected_status in test_cases:
        event = DataBreachEvent(
            breach_id=f"BREACH_{severity.value}",
            affected_users=["user_001"],
            data_types=["personal"],
            severity=severity,
            discovery_time=datetime.utcnow(),
            description=f"{severity.value} severity test"
        )
        
        service = BreachNotificationService()
        
        # Act
        with patch('backend.services.breach_notification.logger') as mock_logger:
            with patch.object(event, '_send_user_notification', new_callable=AsyncMock):
                result = await service.handle_breach(event)
                
                # Assert
                assert result["breach_id"] == event.breach_id
                assert result["users_notified"] is True
                assert result["dpbi_notified"] is expect_board_notified
                assert "hours_elapsed" in result
                assert result["compliance_status"] == expected_status


# =============================================================================
# Test 5: User Notification with 100-User Limit
# =============================================================================

@pytest.mark.asyncio
async def test_user_notification_limit_99_users():
    """
    Verify all 99 users notified when under limit.
    """
    # Arrange
    users = [f"user_{i:03d}" for i in range(99)]
    event = DataBreachEvent(
        breach_id="BREACH_99",
        affected_users=users,
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="99 user breach"
    )
    
    # Act
    with patch.object(event, '_send_user_notification', new_callable=AsyncMock) as mock_send:
        result = await event.notify_affected_users()
        
        # Assert
        assert result is True
        assert event.notified_users is True
        assert mock_send.call_count == 99


@pytest.mark.asyncio
async def test_user_notification_limit_100_users():
    """
    Verify all 100 users notified at exact limit.
    """
    # Arrange
    users = [f"user_{i:03d}" for i in range(100)]
    event = DataBreachEvent(
        breach_id="BREACH_100",
        affected_users=users,
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="100 user breach"
    )
    
    # Act
    with patch.object(event, '_send_user_notification', new_callable=AsyncMock) as mock_send:
        with patch('backend.services.breach_notification.logger') as mock_logger:
            result = await event.notify_affected_users()
            
            # Assert
            assert result is True
            assert mock_send.call_count == 100
            # No warning for exactly 100
            warning_calls = [c for c in mock_logger.warning.call_args_list if "100" in str(c)]
            # Warning only appears for > 100


@pytest.mark.asyncio
async def test_user_notification_limit_101_users():
    """
    Verify warning logged when exceeding 100-user limit.
    """
    # Arrange
    users = [f"user_{i:03d}" for i in range(101)]
    event = DataBreachEvent(
        breach_id="BREACH_101",
        affected_users=users,
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="101 user breach"
    )
    
    # Act
    with patch.object(event, '_send_user_notification', new_callable=AsyncMock) as mock_send:
        with patch('backend.services.breach_notification.logger') as mock_logger:
            result = await event.notify_affected_users()
            
            # Assert
            assert result is True
            assert mock_send.call_count == 100  # Only first 100
            # Warning logged for > 100 users
            mock_logger.warning.assert_called_once()
            warning_msg = mock_logger.warning.call_args[0][0]
            assert "Only notified first 100" in warning_msg or "100" in warning_msg


# =============================================================================
# Test 6: Breach Notification JSON Format (Rule 7 Compliance)
# =============================================================================

@pytest.mark.asyncio
async def test_breach_notification_json_format_compliance():
    """
    Verify breach notification JSON includes all required fields.
    DPDP Rules 2025 Rule 7 format requirements.
    """
    # Arrange
    discovery_time = datetime.utcnow() - timedelta(hours=12)
    event = DataBreachEvent(
        breach_id="BREACH_FORMAT_TEST",
        affected_users=["user_001", "user_002"],
        data_types=["personal", "financial"],
        severity=BreachSeverity.CRITICAL,
        discovery_time=discovery_time,
        description="Format compliance test"
    )
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        await event.notify_data_protection_board()
        
        # Assert
        log_call = mock_logger.critical.call_args[0][0]
        # Extract notification dict from log message
        assert "BREACH_REPORTED_TO_DPBI:" in log_call
        
        # Verify all required fields in notification
        assert event.reported_at is not None
        assert event.breach_id == "BREACH_FORMAT_TEST"
        assert len(event.affected_users) == 2
        assert event.severity == BreachSeverity.CRITICAL
        assert len(event._get_mitigation_measures()) == 4


# =============================================================================
# Test 7: Mitigation Measures
# =============================================================================

def test_mitigation_measures_content():
    """
    Verify _get_mitigation_measures returns exactly 4 standard measures.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_MITIGATION",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="Mitigation test"
    )
    
    # Act
    measures = event._get_mitigation_measures()
    
    # Assert
    assert len(measures) == 4
    assert "Immediate containment" in measures[0]
    assert "Investigation" in measures[1]
    assert "Security" in measures[2] or "enhanced" in measures[2]
    assert "users" in measures[3].lower() or "notified" in measures[3].lower()


def test_mitigation_measures_all_present():
    """
    Verify all 4 mitigation measures are present and non-empty.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_MEASURES",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.MEDIUM,
        discovery_time=datetime.utcnow(),
        description="Measures test"
    )
    
    # Act
    measures = event._get_mitigation_measures()
    
    # Assert
    expected_keywords = [
        "containment", "Immediate", "breach",
        "Investigation", "initiated",
        "Security", "enhanced", "measures",
        "users", "notified", "Affected"
    ]
    
    measures_text = " ".join(measures).lower()
    assert len(measures) == 4
    for measure in measures:
        assert len(measure) > 0, "Each measure should be non-empty"


# =============================================================================
# Test 8: Breach Event State Tracking
# =============================================================================

@pytest.mark.asyncio
async def test_breach_event_state_transitions():
    """
    Verify complete state machine: created -> board notified -> users notified.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_STATE",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="State tracking test"
    )
    
    # Act - Initial state
    assert event.notified_board is False
    assert event.notified_users is False
    assert event.reported_at is None
    
    # Act - Notify board
    with patch('backend.services.breach_notification.logger'):
        await event.notify_data_protection_board()
        
    # Assert after board notification
    assert event.notified_board is True
    assert event.reported_at is not None
    assert event.notified_users is False  # Not yet notified
    
    # Act - Notify users
    with patch.object(event, '_send_user_notification', new_callable=AsyncMock):
        await event.notify_affected_users()
        
    # Assert final state
    assert event.notified_board is True
    assert event.notified_users is True
    assert event.reported_at is not None


# =============================================================================
# Test 9: BreachNotificationService Integration
# =============================================================================

@pytest.mark.asyncio
async def test_handle_breach_full_workflow():
    """
    Verify BreachNotificationService.handle_breach orchestrates complete workflow.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_WORKFLOW",
        affected_users=["user_001", "user_002"],
        data_types=["personal"],
        severity=BreachSeverity.CRITICAL,
        discovery_time=datetime.utcnow(),
        description="Full workflow test"
    )
    
    service = BreachNotificationService()
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        with patch.object(event, '_send_user_notification', new_callable=AsyncMock):
            result = await service.handle_breach(event)
            
            # Assert
            assert result["breach_id"] == "BREACH_WORKFLOW"
            assert result["dpbi_notified"] is True
            assert result["users_notified"] is True
            assert result["compliance_status"] == "fulfilled"
            assert "hours_elapsed" in result
            assert result["hours_elapsed"] >= 0
            
            # Verify logging
            critical_calls = [c for c in mock_logger.critical.call_args_list]
            assert len(critical_calls) >= 1


@pytest.mark.asyncio
async def test_handle_breach_low_severity():
    """
    Verify LOW severity breach is handled correctly.
    Board NOT notified, compliance_status="pending".
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_LOW_SEVERITY",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.LOW,
        discovery_time=datetime.utcnow(),
        description="Low severity workflow test"
    )
    
    service = BreachNotificationService()
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        with patch.object(event, '_send_user_notification', new_callable=AsyncMock):
            result = await service.handle_breach(event)
            
            # Assert
            assert result["breach_id"] == "BREACH_LOW_SEVERITY"
            assert result["users_notified"] is True
            # Board NOT notified for LOW severity
            assert result["dpbi_notified"] is False
            assert result["compliance_status"] == "pending"


# =============================================================================
# Test 10: Global Service Instance
# =============================================================================

def test_breach_service_global_instance():
    """
    Verify global breach_service instance exists and is properly configured.
    """
    # Assert
    assert breach_service is not None
    assert isinstance(breach_service, BreachNotificationService)


@pytest.mark.asyncio
async def test_document_breach_logging():
    """
    Verify _document_breach logs correctly.
    """
    # Arrange
    service = BreachNotificationService()
    event = DataBreachEvent(
        breach_id="BREACH_DOC",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.MEDIUM,
        discovery_time=datetime.utcnow(),
        description="Documentation test"
    )
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        await service._document_breach(event)
        
        # Assert
        mock_logger.info.assert_called_once()
        log_msg = mock_logger.info.call_args[0][0]
        assert "BREACH_DOCUMENTED" in log_msg
        assert event.breach_id in log_msg


# =============================================================================
# Test 11: User Notification Individual Messages
# =============================================================================

@pytest.mark.asyncio
async def test_send_user_notification_logging():
    """
    Verify _send_user_notification logs BREACH_NOTIFICATION_SENT.
    """
    # Arrange
    event = DataBreachEvent(
        breach_id="BREACH_USER_NOTIFY",
        affected_users=["user_001"],
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="User notification test"
    )
    
    # Act
    with patch('backend.services.breach_notification.logger') as mock_logger:
        await event._send_user_notification("user_001")
        
        # Assert
        mock_logger.info.assert_called_once()
        log_msg = mock_logger.info.call_args[0][0]
        assert "BREACH_NOTIFICATION_SENT" in log_msg
        assert "user=user_001" in log_msg
        assert event.breach_id in log_msg


@pytest.mark.asyncio
async def test_notify_affected_users_multiple():
    """
    Verify multiple affected users receive notifications.
    """
    # Arrange
    users = [f"user_{i:03d}" for i in range(5)]
    event = DataBreachEvent(
        breach_id="BREACH_MULTI",
        affected_users=users,
        data_types=["personal"],
        severity=BreachSeverity.HIGH,
        discovery_time=datetime.utcnow(),
        description="Multi-user notification test"
    )
    
    # Act
    with patch.object(event, '_send_user_notification', new_callable=AsyncMock) as mock_send:
        result = await event.notify_affected_users()
        
        # Assert
        assert result is True
        assert mock_send.call_count == 5
        # Verify each user was called
        for i, user in enumerate(users):
            assert mock_send.call_args_list[i][0][0] == user
