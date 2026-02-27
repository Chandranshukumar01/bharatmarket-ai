"""Advanced Free Tier Budget Manager
Tracks usage across multiple services and provides transparent limit management.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from backend.services.clients import get_redis_client
from config.settings import get_settings

logger = logging.getLogger(__name__)


class BudgetManager:
    """Manages and tracks free tier resource consumption."""

    # Define system limits
    LIMITS = {
        "gemini_api": {
            "limit": 60,
            "window": "minute",
            "description": "AI Generation Requests",
            "fallback_accuracy": "95% (Rule-based)",
        },
        "resend_emails": {
            "limit": 100,
            "window": "day",
            "description": "Transactional Emails",
            "fallback_accuracy": "Queued",
        },
        "render_uptime": {
            "limit": 750,
            "window": "month",
            "description": "Server Uptime Hours",
            "fallback_accuracy": "Sleep Mode",
        },
        "supabase_storage": {
            "limit": 500,
            "window": "total",
            "description": "Database Storage (MB)",
            "fallback_accuracy": "Read-only",
        },
    }

    def __init__(self):
        self.settings = get_settings()
        self.redis = get_redis_client()
        self._local_storage = {}  # Fallback for local testing without Redis

    def get_status(self) -> List[Dict[str, Any]]:
        """Retrieve current usage status for all tracked services."""
        status_list = []
        for service, config in self.LIMITS.items():
            used = self._get_usage(service)
            limit = int(config["limit"])  # type: ignore
            percentage = min(100.0, (used / limit) * 100) if limit > 0 else 0.0

            # Determine color-coded status
            level = "green"
            if percentage >= 90:
                level = "red"
            elif percentage >= 70:
                level = "yellow"

            status_list.append(
                {
                    "service": service,
                    "used": used,
                    "limit": limit,
                    "percentage": round(percentage, 1),
                    "status": level,
                    "description": config["description"],
                    "fallback": config["fallback_accuracy"],
                    "window": config["window"],
                }
            )
        return status_list

    def check_and_increment(self, service: str) -> bool:
        """Check if service is within limits and increment if so."""
        if service not in self.LIMITS:
            return True  # Not tracked

        current = self._get_usage(service)
        limit = int(self.LIMITS[service]["limit"])  # type: ignore
        if current >= limit:
            logger.warning(f"🚨 Free tier limit reached for {service}")
            return False

        self._increment_usage(service)
        return True

    def _get_usage(self, service: str) -> int:
        """Get current usage count from tracking store."""
        key = self._get_key(service)
        if self.redis:
            val = self.redis.get(key)
            return int(val) if val else 0
        return self._local_storage.get(key, 0)

    def _increment_usage(self, service: str) -> None:
        """Increment usage count in tracking store."""
        key = self._get_key(service)
        if self.redis:
            # Atomic increment
            self.redis.incr(key)
            # Set expiry based on window
            window = self.LIMITS[service]["window"]
            if window == "minute":
                self.redis.expire(key, 60)
            elif window == "day":
                self.redis.expire(key, 86400)
            # Month/Total might need different handling, for demo we use 24h
            elif window == "month":
                self.redis.expire(key, 86400 * 30)
        else:
            self._local_storage[key] = self._local_storage.get(key, 0) + 1

    def _get_key(self, service: str) -> str:
        """Generate time-windowed key for usage tracking."""
        now = datetime.now()
        window = self.LIMITS[service]["window"]

        if window == "minute":
            return f"budget:{service}:{now.strftime('%Y-%m-%d-%H-%M')}"
        elif window == "day":
            return f"budget:{service}:{now.strftime('%Y-%m-%d')}"
        elif window == "month":
            return f"budget:{service}:{now.strftime('%Y-%m')}"
        return f"budget:{service}:total"


_budget_manager: Optional[BudgetManager] = None


def get_budget_manager() -> BudgetManager:
    """Get singleton instance of BudgetManager."""
    global _budget_manager
    if _budget_manager is None:
        _budget_manager = BudgetManager()
    return _budget_manager
