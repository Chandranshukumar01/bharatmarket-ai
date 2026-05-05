"""System resource monitoring module.

Provides monitoring capabilities for system resources like memory and CPU.
Used for detecting resource exhaustion and triggering graceful degradation.
"""

import logging
from typing import Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

logger = logging.getLogger(__name__)


class ResourceMonitor:
    """Monitor system resources (memory, CPU) for exhaustion detection.

    Used in production to detect when the system is under stress and
    trigger graceful degradation or circuit breaker patterns.
    """

    def __init__(self):
        self.memory_threshold = 100 * 1024 * 1024  # 100MB minimum
        self.cpu_threshold = 95.0  # 95% CPU threshold

    def check_memory(self) -> bool:
        """Check if system has sufficient memory available.

        Returns True if memory is sufficient, False if exhausted.
        """
        if not PSUTIL_AVAILABLE:
            logger.warning("psutil not available, assuming memory OK")
            return True

        try:
            mem = psutil.virtual_memory()
            available = mem.available

            if available < self.memory_threshold:
                logger.warning(f"Low memory detected: {available} bytes available")
                return False

            return True
        except Exception as e:
            logger.error(f"Failed to check memory: {e}")
            return True  # Fail open - assume OK if we can't check

    def check_cpu(self) -> bool:
        """Check if CPU usage is within acceptable limits.

        Returns True if CPU usage is acceptable, False if exhausted.
        """
        if not PSUTIL_AVAILABLE:
            logger.warning("psutil not available, assuming CPU OK")
            return True

        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)

            if cpu_percent > self.cpu_threshold:
                logger.warning(f"High CPU detected: {cpu_percent}%")
                return False

            return True
        except Exception as e:
            logger.error(f"Failed to check CPU: {e}")
            return True  # Fail open - assume OK if we can't check

    def get_stats(self) -> dict:
        """Get current resource statistics."""
        if not PSUTIL_AVAILABLE:
            return {"error": "psutil not available"}

        try:
            mem = psutil.virtual_memory()
            cpu = psutil.cpu_percent(interval=0.1)

            return {
                "memory": {
                    "total": mem.total,
                    "available": mem.available,
                    "percent": mem.percent,
                    "sufficient": self.check_memory(),
                },
                "cpu": {
                    "percent": cpu,
                    "sufficient": self.check_cpu(),
                },
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {"error": str(e)}


# Global instance
resource_monitor = ResourceMonitor()
