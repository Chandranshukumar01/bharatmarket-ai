"""Breach notification system for DPDP Act 2023 compliance.

2026 REFACTOR: Now supports Dependency Injection for testability.
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Optional, Callable, Awaitable
from enum import Enum
import logging
import asyncio
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class BreachNotificationConfig:
    """Configuration for breach notification - enables DI for testing."""

    breach_log_path: str = "data/breach_log.json"
    dpbi_max_retries: int = 3
    dpbi_base_delay: float = 0.5
    user_max_retries: int = 3
    user_base_delay: float = 0.25
    max_users_to_notify: int = 100

    # Injected dependencies for testing
    sleep_fn: Optional[Callable[[float], Awaitable[None]]] = None
    file_exists_fn: Optional[Callable[[str], bool]] = None
    file_read_fn: Optional[Callable[[str], str]] = None
    file_write_fn: Optional[Callable[[str, str], None]] = None
    mkdir_fn: Optional[Callable[[str], None]] = None
    now_fn: Optional[Callable[[], datetime]] = None

    # Test mode
    test_mode: bool = False


class BreachSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DataBreachEvent:
    """Represents a data breach incident."""

    def __init__(
        self,
        breach_id: str,
        affected_users: List[str],
        data_types: List[str],
        severity: BreachSeverity,
        discovery_time: datetime,
        description: str,
        config: Optional[BreachNotificationConfig] = None,
    ):
        self.breach_id = breach_id
        self.affected_users = affected_users
        self.data_types = data_types
        self.severity = severity
        self.discovery_time = discovery_time
        self.description = description
        self.config = config or BreachNotificationConfig()
        self.notified_board = False
        self.notified_users = False
        self.reported_at = None

    async def _sleep(self, delay: float) -> None:
        """Sleep with DI support."""
        if self.config.sleep_fn:
            await self.config.sleep_fn(delay)
        else:
            await asyncio.sleep(delay)

    def _now(self) -> datetime:
        """Get current time with DI support."""
        if self.config.now_fn:
            return self.config.now_fn()
        return datetime.utcnow()

    async def notify_data_protection_board(self) -> bool:
        """Notify DPBI within 72 hours as per DPDP Section 8."""
        for attempt in range(1, self.config.dpbi_max_retries + 1):
            try:
                self.reported_at = self._now()
                notification = {
                    "breach_id": self.breach_id,
                    "reported_at": self.reported_at.isoformat(),
                    "discovery_time": self.discovery_time.isoformat(),
                    "affected_users_count": len(self.affected_users),
                    "data_categories": self.data_types,
                    "severity": self.severity.value,
                    "description": self.description,
                    "mitigation_measures": self._get_mitigation_measures(),
                }

                # Submit to DPBI portal (mock implementation)
                logger.critical(f"BREACH_REPORTED_TO_DPBI: {notification}")
                self.notified_board = True
                return True
            except Exception as exc:
                if attempt >= self.config.dpbi_max_retries:
                    logger.error("DPBI notification failed after retries: %s", exc)
                    return False
                await self._sleep(self.config.dpbi_base_delay * (2 ** (attempt - 1)))
        return False

    async def notify_affected_users(self) -> bool:
        """Notify affected users as per DPDP Rules."""
        for user_id in self.affected_users[: self.config.max_users_to_notify]:
            await self._send_user_notification(user_id)

        if len(self.affected_users) > self.config.max_users_to_notify:
            logger.warning(
                f"BREACH: Only notified first {self.config.max_users_to_notify} of {len(self.affected_users)} users"
            )

        self.notified_users = True
        return True

    async def _send_user_notification(self, user_id: str):
        """Send breach notification to user."""
        for attempt in range(1, self.config.user_max_retries + 1):
            try:
                # Implementation would send email/SMS
                logger.info(
                    f"BREACH_NOTIFICATION_SENT: user={user_id}, breach={self.breach_id}"
                )
                return
            except Exception as exc:
                if attempt >= self.config.user_max_retries:
                    logger.error("User notification failed for %s: %s", user_id, exc)
                    return
                await self._sleep(self.config.user_base_delay * (2 ** (attempt - 1)))

    def _get_mitigation_measures(self) -> List[str]:
        """Get list of mitigation measures taken."""
        return [
            "Immediate containment of breach",
            "Investigation initiated",
            "Security measures enhanced",
            "Affected users being notified",
        ]


class BreachNotificationService:
    """Handle DPDP-compliant breach notifications with DI support."""

    def __init__(self, config: Optional[BreachNotificationConfig] = None):
        self.config = config or BreachNotificationConfig()
        # Minimal durable-in-process register until DB-backed storage is wired.
        self._breach_log: List[Dict] = []
        self._load_breach_log()

    def _file_exists(self, path: str) -> bool:
        """Check if file exists with DI support."""
        if self.config.file_exists_fn:
            return self.config.file_exists_fn(path)
        return os.path.exists(path)

    def _file_read(self, path: str) -> str:
        """Read file with DI support."""
        if self.config.file_read_fn:
            return self.config.file_read_fn(path)
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def _file_write(self, path: str, content: str) -> None:
        """Write file with DI support."""
        if self.config.file_write_fn:
            self.config.file_write_fn(path, content)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

    def _mkdir(self, path: str) -> None:
        """Create directory with DI support."""
        if self.config.mkdir_fn:
            self.config.mkdir_fn(path)
        else:
            os.makedirs(path, exist_ok=True)

    def _now(self) -> datetime:
        """Get current time with DI support."""
        if self.config.now_fn:
            return self.config.now_fn()
        return datetime.utcnow()

    def _load_breach_log(self) -> None:
        """Load breach log from persistent storage."""
        try:
            if self._file_exists(self.config.breach_log_path):
                content = self._file_read(self.config.breach_log_path)
                self._breach_log = json.loads(content)
                logger.info(
                    f"Loaded {len(self._breach_log)} breach records from {self.config.breach_log_path}"
                )
        except Exception as e:
            logger.error(f"Failed to load breach log: {e}")
            self._breach_log = []

    def _persist_breach_log(self) -> None:
        """Persist breach log to disk."""
        try:
            # Ensure directory exists
            self._mkdir(os.path.dirname(self.config.breach_log_path))
            self._file_write(
                self.config.breach_log_path,
                json.dumps(self._breach_log, indent=2, default=str),
            )
        except Exception as e:
            logger.error(f"Failed to persist breach log: {e}")

    async def handle_breach(self, event: DataBreachEvent) -> Dict:
        """Handle breach notification workflow."""
        # 1. Immediate internal logging
        logger.critical(f"DATA_BREACH_DETECTED: {event.breach_id}")

        # 2. Notify Data Protection Board within 72 hours (for high/critical)
        if event.severity in [BreachSeverity.HIGH, BreachSeverity.CRITICAL]:
            await event.notify_data_protection_board()

        # 3. Notify affected users
        await event.notify_affected_users()

        # 4. Document everything
        await self._document_breach(event)

        return {
            "breach_id": event.breach_id,
            "dpbi_notified": event.notified_board,
            "users_notified": event.notified_users,
            "compliance_status": "fulfilled" if event.notified_board else "pending",
            "hours_elapsed": self._hours_since_discovery(event.discovery_time),
        }

    async def _document_breach(self, event: DataBreachEvent):
        """Document breach for records."""
        record = {
            "breach_id": event.breach_id,
            "severity": event.severity.value,
            "affected_users_count": len(event.affected_users),
            "data_types": event.data_types,
            "discovery_time": event.discovery_time.isoformat(),
            "reported_at": event.reported_at.isoformat() if event.reported_at else None,
            "notified_board": event.notified_board,
            "notified_users": event.notified_users,
            "description": event.description,
        }
        self._breach_log.append(record)
        self._persist_breach_log()
        logger.info(f"BREACH_DOCUMENTED: {event.breach_id}")

    def _hours_since_discovery(self, discovery_time: datetime) -> float:
        """Calculate hours since breach discovery."""
        return (self._now() - discovery_time).total_seconds() / 3600


# Global instance (for backward compatibility)
breach_service = BreachNotificationService()
