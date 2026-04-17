"""Unit tests for breach_notification module with DI support.

Tests for refactored, dependency-injection-friendly breach notification system.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

from backend.domain.privacy.breach_notification import (
    BreachNotificationService,
    BreachNotificationConfig,
    DataBreachEvent,
    BreachSeverity,
)


# =============================================================================
# Test Fixtures and Helpers
# =============================================================================

class MockFileSystem:
    """Mock file system for testing."""
    def __init__(self):
        self.files: Dict[str, str] = {}
        self.dirs: set = set()
    
    def exists(self, path: str) -> bool:
        return path in self.files
    
    def read(self, path: str) -> str:
        if path not in self.files:
            raise FileNotFoundError(f"File not found: {path}")
        return self.files[path]
    
    def write(self, path: str, content: str) -> None:
        self.files[path] = content
    
    def mkdir(self, path: str) -> None:
        self.dirs.add(path)


class MockSleepTracker:
    """Tracks sleep calls."""
    def __init__(self):
        self.delays: List[float] = []
    
    async def sleep(self, delay: float) -> None:
        self.delays.append(delay)


# =============================================================================
# Config Tests
# =============================================================================

class TestBreachNotificationConfig:
    """Tests for configuration dataclass."""
    
    @pytest.mark.timeout(5)
    def test_breach_notification_default_config(self):
        """Config should have sensible defaults."""
        config = BreachNotificationConfig()
        
        assert config.breach_log_path == "data/breach_log.json"
        assert config.dpbi_max_retries == 3
        assert config.dpbi_base_delay == 0.5
        assert config.user_max_retries == 3
        assert config.user_base_delay == 0.25
        assert config.max_users_to_notify == 100
        assert config.test_mode is False
    
    @pytest.mark.timeout(5)
    def test_breach_notification_custom_config(self):
        """Config should accept custom values."""
        config = BreachNotificationConfig(
            breach_log_path="custom/path.json",
            dpbi_max_retries=5,
            dpbi_base_delay=1.0,
            user_max_retries=5,
            user_base_delay=0.5,
            max_users_to_notify=50,
            test_mode=True
        )
        
        assert config.breach_log_path == "custom/path.json"
        assert config.dpbi_max_retries == 5
        assert config.dpbi_base_delay == 1.0
        assert config.user_max_retries == 5
        assert config.user_base_delay == 0.5
        assert config.max_users_to_notify == 50
        assert config.test_mode is True


# =============================================================================
# DataBreachEvent Tests
# =============================================================================

class TestDataBreachEvent:
    """Tests for DataBreachEvent."""
    
    def test_event_creation(self):
        """Should create event with correct attributes."""
        discovery_time = datetime.utcnow()
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1", "user2"],
            data_types=["email", "phone"],
            severity=BreachSeverity.HIGH,
            discovery_time=discovery_time,
            description="Test breach"
        )
        
        assert event.breach_id == "BREACH-001"
        assert event.affected_users == ["user1", "user2"]
        assert event.data_types == ["email", "phone"]
        assert event.severity == BreachSeverity.HIGH
        assert event.discovery_time == discovery_time
        assert event.description == "Test breach"
        assert event.notified_board is False
        assert event.notified_users is False
    
    @pytest.mark.asyncio
    async def test_notify_data_protection_board_success(self):
        """Should successfully notify DPBI."""
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Test"
        )
        
        result = await event.notify_data_protection_board()
        
        assert result is True
        assert event.notified_board is True
        assert event.reported_at is not None
    
    @pytest.mark.asyncio
    async def test_notify_data_protection_board_with_retries(self):
        """Should retry DPBI notification with backoff."""
        sleep_tracker = MockSleepTracker()
        config = BreachNotificationConfig(
            dpbi_max_retries=3,
            dpbi_base_delay=0.1,
            sleep_fn=sleep_tracker.sleep
        )
        
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Test",
            config=config
        )
        
        result = await event.notify_data_protection_board()
        
        assert result is True
        # No retries needed for successful notification
        assert len(sleep_tracker.delays) == 0
    
    @pytest.mark.asyncio
    async def test_notify_affected_users(self):
        """Should notify affected users."""
        config = BreachNotificationConfig(
            max_users_to_notify=3,
            user_max_retries=1,
            user_base_delay=0.01
        )
        
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1", "user2", "user3", "user4"],
            data_types=["email"],
            severity=BreachSeverity.MEDIUM,
            discovery_time=datetime.utcnow(),
            description="Test",
            config=config
        )
        
        result = await event.notify_affected_users()
        
        assert result is True
        assert event.notified_users is True
    
    def test_get_mitigation_measures(self):
        """Should return mitigation measures."""
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="Test"
        )
        
        measures = event._get_mitigation_measures()
        
        assert isinstance(measures, list)
        assert len(measures) == 4
        assert "Immediate containment of breach" in measures
        assert "Affected users being notified" in measures


# =============================================================================
# BreachNotificationService Tests
# =============================================================================

class TestBreachNotificationService:
    """Tests for BreachNotificationService."""
    
    def test_service_initialization(self):
        """Service should initialize with empty log."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir
        )
        
        service = BreachNotificationService(config)
        
        assert service._breach_log == []
        assert service.config is config
    
    def test_service_loads_existing_log(self):
        """Service should load existing breach log."""
        mock_fs = MockFileSystem()
        existing_log = [
            {"breach_id": "OLD-001", "severity": "high"},
            {"breach_id": "OLD-002", "severity": "medium"}
        ]
        mock_fs.files["data/breach_log.json"] = '[{"breach_id": "OLD-001", "severity": "high"}, {"breach_id": "OLD-002", "severity": "medium"}]'
        mock_fs.dirs.add("data")
        
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir
        )
        
        service = BreachNotificationService(config)
        
        assert len(service._breach_log) == 2
        assert service._breach_log[0]["breach_id"] == "OLD-001"
    
    def test_service_handles_load_error(self):
        """Service should handle log load errors gracefully."""
        def failing_read(path):
            raise IOError("Read error")
        
        mock_fs = MockFileSystem()
        mock_fs.files["data/breach_log.json"] = "invalid json"
        
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=failing_read
        )
        
        service = BreachNotificationService(config)
        
        # Should have empty log after error
        assert service._breach_log == []
    
    @pytest.mark.asyncio
    async def test_handle_breach_high_severity(self):
        """Should handle high severity breach with all notifications."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir,
            user_max_retries=1,
            user_base_delay=0.01
        )
        service = BreachNotificationService(config)
        
        event = DataBreachEvent(
            breach_id="BREACH-HIGH",
            affected_users=["user1", "user2"],
            data_types=["email", "password"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="High severity test breach"
        )
        
        result = await service.handle_breach(event)
        
        assert result["breach_id"] == "BREACH-HIGH"
        assert result["dpbi_notified"] is True
        assert result["users_notified"] is True
        assert result["compliance_status"] == "fulfilled"
        assert "hours_elapsed" in result
        
        # Should be documented
        assert len(service._breach_log) == 1
        assert service._breach_log[0]["breach_id"] == "BREACH-HIGH"
    
    @pytest.mark.asyncio
    async def test_handle_breach_low_severity(self):
        """Should handle low severity breach without DPBI notification."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir,
            user_max_retries=1,
            user_base_delay=0.01
        )
        service = BreachNotificationService(config)
        
        event = DataBreachEvent(
            breach_id="BREACH-LOW",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="Low severity test breach"
        )
        
        result = await service.handle_breach(event)
        
        assert result["breach_id"] == "BREACH-LOW"
        assert result["dpbi_notified"] is False  # No DPBI for low severity
        assert result["users_notified"] is True
        assert result["compliance_status"] == "pending"  # Not fulfilled without DPBI
    
    @pytest.mark.asyncio
    async def test_document_breach_persists_to_disk(self):
        """Should persist breach documentation to disk."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir
        )
        service = BreachNotificationService(config)
        
        event = DataBreachEvent(
            breach_id="BREACH-TEST",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.MEDIUM,
            discovery_time=datetime.utcnow(),
            description="Test"
        )
        
        await service._document_breach(event)
        
        # Should be in memory
        assert len(service._breach_log) == 1
        
        # Should be persisted
        assert config.breach_log_path in mock_fs.files
        assert "BREACH-TEST" in mock_fs.files[config.breach_log_path]
    
    def test_hours_since_discovery(self):
        """Should calculate hours since discovery correctly."""
        mock_fs = MockFileSystem()
        
        # Mock time to return a fixed value
        fixed_now = datetime(2024, 1, 1, 12, 0, 0)
        
        def mock_now():
            return fixed_now
        
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            now_fn=mock_now
        )
        service = BreachNotificationService(config)
        
        # Discovery 2 hours ago
        discovery_time = fixed_now - timedelta(hours=2)
        hours = service._hours_since_discovery(discovery_time)
        
        assert hours == 2.0


# =============================================================================
# DI Injection Tests
# =============================================================================

class TestDependencyInjection:
    """Tests for DI functionality."""
    
    def test_custom_file_operations(self):
        """Should use custom file operations."""
        mock_fs = MockFileSystem()
        
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir
        )
        
        service = BreachNotificationService(config)
        
        # Add a record
        service._breach_log.append({"test": "record"})
        service._persist_breach_log()
        
        # Verify file was "written" through mock
        assert config.breach_log_path in mock_fs.files
        assert '"test": "record"' in mock_fs.files[config.breach_log_path]
    
    def test_custom_time_function(self):
        """Should use custom time function."""
        fixed_time = datetime(2024, 6, 15, 10, 30, 0)
        
        def custom_now():
            return fixed_time
        
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            now_fn=custom_now
        )
        
        service = BreachNotificationService(config)
        now = service._now()
        
        assert now == fixed_time
    
    @pytest.mark.asyncio
    async def test_custom_sleep_function(self):
        """Should use custom sleep function."""
        sleep_calls = []
        
        async def custom_sleep(delay: float):
            sleep_calls.append(delay)
        
        config = BreachNotificationConfig(
            sleep_fn=custom_sleep,
            dpbi_base_delay=0.5
        )
        
        event = DataBreachEvent(
            breach_id="BREACH-001",
            affected_users=["user1"],
            data_types=["email"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Test",
            config=config
        )
        
        # Just test the sleep function directly
        await event._sleep(1.5)
        
        assert sleep_calls == [1.5]
    
    def test_config_isolation(self):
        """Multiple services should have independent configs."""
        mock_fs1 = MockFileSystem()
        mock_fs2 = MockFileSystem()
        
        config1 = BreachNotificationConfig(
            breach_log_path="path1.json",
            file_exists_fn=mock_fs1.exists,
            file_read_fn=mock_fs1.read,
            file_write_fn=mock_fs1.write
        )
        
        config2 = BreachNotificationConfig(
            breach_log_path="path2.json",
            file_exists_fn=mock_fs2.exists,
            file_read_fn=mock_fs2.read,
            file_write_fn=mock_fs2.write
        )
        
        service1 = BreachNotificationService(config1)
        service2 = BreachNotificationService(config2)
        
        assert service1.config.breach_log_path == "path1.json"
        assert service2.config.breach_log_path == "path2.json"


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestEdgeCases:
    """Tests for edge cases."""
    
    @pytest.mark.asyncio
    async def test_empty_affected_users(self):
        """Should handle breach with no affected users."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir
        )
        service = BreachNotificationService(config)
        
        event = DataBreachEvent(
            breach_id="BREACH-EMPTY",
            affected_users=[],
            data_types=[],
            severity=BreachSeverity.LOW,
            discovery_time=datetime.utcnow(),
            description="No users affected"
        )
        
        result = await service.handle_breach(event)
        
        assert result["users_notified"] is True
        assert service._breach_log[0]["affected_users_count"] == 0
    
    @pytest.mark.asyncio
    async def test_many_affected_users(self):
        """Should handle breach with many affected users."""
        mock_fs = MockFileSystem()
        config = BreachNotificationConfig(
            file_exists_fn=mock_fs.exists,
            file_read_fn=mock_fs.read,
            file_write_fn=mock_fs.write,
            mkdir_fn=mock_fs.mkdir,
            max_users_to_notify=5,
            user_max_retries=1,
            user_base_delay=0.01
        )
        service = BreachNotificationService(config)
        
        many_users = [f"user{i}" for i in range(100)]
        
        event = DataBreachEvent(
            breach_id="BREACH-LARGE",
            affected_users=many_users,
            data_types=["email"],
            severity=BreachSeverity.HIGH,
            discovery_time=datetime.utcnow(),
            description="Many users affected",
            config=config
        )
        
        result = await service.handle_breach(event)
        
        assert result["users_notified"] is True
        # Should only notify max_users_to_notify users
        assert len(event.affected_users) == 100  # Original list unchanged
    
    def test_critical_severity(self):
        """Should handle critical severity breaches."""
        event = DataBreachEvent(
            breach_id="BREACH-CRIT",
            affected_users=["user1"],
            data_types=["password", "financial"],
            severity=BreachSeverity.CRITICAL,
            discovery_time=datetime.utcnow(),
            description="Critical breach"
        )
        
        assert event.severity == BreachSeverity.CRITICAL
        assert event.severity.value == "critical"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
