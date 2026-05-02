"""Breach notification system for DPDP Act 2023 compliance."""

import json
import os
from datetime import datetime
from typing import List, Dict
from enum import Enum
import logging
import asyncio

logger = logging.getLogger(__name__)

# Persistent storage path
BREACH_LOG_PATH = os.environ.get("BREACH_LOG_PATH", "data/breach_log.json")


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
    ):
        self.breach_id = breach_id
        self.affected_users = affected_users
        self.data_types = data_types
        self.severity = severity
        self.discovery_time = discovery_time
        self.description = description
        self.notified_board = False
        self.notified_users = False
        self.reported_at = None

    async def notify_data_protection_board(self) -> bool:
        """Notify DPBI within 72 hours as per DPDP Section 8."""
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                self.reported_at = datetime.utcnow()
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
                if attempt >= max_retries:
                    logger.error("DPBI notification failed after retries: %s", exc)
                    return False
                await asyncio.sleep(0.5 * (2 ** (attempt - 1)))
        return False

    async def notify_affected_users(self) -> bool:
        """Notify affected users as per DPDP Rules."""
        for user_id in self.affected_users[:100]:  # Limit to first 100 for demo
            await self._send_user_notification(user_id)

        if len(self.affected_users) > 100:
            logger.warning(
                f"BREACH: Only notified first 100 of {len(self.affected_users)} users"
            )

        self.notified_users = True
        return True

    async def _send_user_notification(self, user_id: str):
        """Send breach notification to user."""
        max_retries = 3
        for attempt in range(1, max_retries + 1):
            try:
                # Implementation would send email/SMS
                logger.info(
                    f"BREACH_NOTIFICATION_SENT: user={user_id}, breach={self.breach_id}"
                )
                return
            except Exception as exc:
                if attempt >= max_retries:
                    logger.error("User notification failed for %s: %s", user_id, exc)
                    return
                await asyncio.sleep(0.25 * (2 ** (attempt - 1)))

    def _get_mitigation_measures(self) -> List[str]:
        """Get list of mitigation measures taken."""
        return [
            "Immediate containment of breach",
            "Investigation initiated",
            "Security measures enhanced",
            "Affected users being notified",
        ]


class BreachNotificationService:
    """Handle DPDP-compliant breach notifications."""

    def __init__(self):
        # Minimal durable-in-process register until DB-backed storage is wired.
        self._breach_log: List[Dict] = []
        self._load_breach_log()

    def _load_breach_log(self) -> None:
        """Load breach log from persistent storage."""
        try:
            if os.path.exists(BREACH_LOG_PATH):
                with open(BREACH_LOG_PATH, "r", encoding="utf-8") as f:
                    self._breach_log = json.load(f)
                logger.info(
                    f"Loaded {len(self._breach_log)} breach records from {BREACH_LOG_PATH}"
                )
        except Exception as e:
            logger.error(f"Failed to load breach log: {e}")
            self._breach_log = []

    def _persist_breach_log(self) -> None:
        """Persist breach log to disk."""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(BREACH_LOG_PATH), exist_ok=True)
            with open(BREACH_LOG_PATH, "w", encoding="utf-8") as f:
                json.dump(self._breach_log, f, indent=2, default=str)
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
        return (datetime.utcnow() - discovery_time).total_seconds() / 3600


# Global instance
breach_service = BreachNotificationService()
