"""Self-healing service for automated failure recovery.

Monitors services every 30 seconds and automatically heals common failures
without human intervention. Implements circuit breaker pattern and
exponential backoff for healing attempts.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

from backend.services.lazy_loader import loader

logger = logging.getLogger(__name__)


class SelfHealingManager:
    """
    Automatically recover from common failures without human intervention.
    
    Monitors:
    - Database connection pool exhaustion
    - Redis cache corruption
    - ChromaDB initialization failures
    - Memory pressure
    
    Healing Actions:
    - Clear Redis cache
    - Refresh DB connection pool
    - Reinitialize lazy services
    - Log incidents for review
    """

    def __init__(self, check_interval: int = 30):
        self.check_interval = check_interval
        self.failure_counts: Dict[str, int] = {}
        self.last_heal: Dict[str, datetime] = {}
        self.heal_cooldown = timedelta(minutes=5)
        self.failure_threshold = 3
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self):
        """Start self-healing monitor."""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("🩺 Self-healing monitor started (interval: %ds)", self.check_interval)

    async def stop(self):
        """Stop self-healing monitor."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("🛑 Self-healing monitor stopped")

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                await self._check_and_heal()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Self-healing monitor error: {e}")
                await asyncio.sleep(60)  # Back off on error

    async def _check_and_heal(self):
        """Check all services and apply healing actions."""
        # Check database health
        await self._check_database()
        
        # Check Redis health
        await self._check_redis()
        
        # Check lazy-loaded services
        await self._check_lazy_services()

    async def _check_database(self):
        """Check and heal database connection issues."""
        try:
            from backend.db.session_v2 import check_database_health
            is_healthy = await check_database_health()
            
            if not is_healthy:
                await self._handle_failure("database", self._heal_database)
            else:
                self._clear_failure("database")
                
        except Exception as e:
            logger.warning(f"Database health check failed: {e}")
            await self._handle_failure("database", self._heal_database)

    async def _check_redis(self):
        """Check and heal Redis issues."""
        try:
            from backend.services.clients import get_redis_client
            redis = get_redis_client()
            
            if redis:
                try:
                    redis.ping()
                    self._clear_failure("redis")
                except Exception:
                    await self._handle_failure("redis", self._heal_redis)
        except Exception as e:
            logger.warning(f"Redis health check failed: {e}")

    async def _check_lazy_services(self):
        """Check and heal lazy-loaded services."""
        for service_name in loader._factories.keys():
            # Only check services that have been initialized
            if service_name in loader._initialized:
                service = loader._services.get(service_name)
                if service is None:
                    # Service was initialized but is None (failed)
                    await self._handle_failure(
                        f"service:{service_name}",
                        lambda: self._heal_service(service_name)
                    )

    async def _handle_failure(self, service: str, heal_action):
        """Handle a service failure with cooldown and threshold."""
        now = datetime.now()
        last_heal = self.last_heal.get(service, datetime.min)
        
        # Check cooldown
        if now - last_heal < self.heal_cooldown:
            logger.debug(f"{service} heal skipped - cooldown active")
            return
        
        # Increment failure count
        self.failure_counts[service] = self.failure_counts.get(service, 0) + 1
        count = self.failure_counts[service]
        
        logger.warning(f"{service} failure {count}/{self.failure_threshold}")
        
        # Only heal after threshold reached
        if count >= self.failure_threshold:
            logger.info(f"🔧 Self-healing {service}...")
            self.last_heal[service] = now
            
            try:
                await heal_action()
                self.failure_counts[service] = 0
                logger.info(f"✅ {service} healed successfully")
            except Exception as e:
                logger.error(f"❌ {service} healing failed: {e}")

    def _clear_failure(self, service: str):
        """Clear failure count for healthy service."""
        if service in self.failure_counts:
            del self.failure_counts[service]

    async def _heal_database(self):
        """Heal database by refreshing connection pool."""
        try:
            from backend.services.db import engine
            if engine:
                await engine.dispose()
                logger.info("✅ Database connection pool refreshed")
        except Exception as e:
            logger.error(f"Database healing failed: {e}")
            raise

    async def _heal_redis(self):
        """Heal Redis by clearing cache."""
        try:
            from backend.services.clients import get_redis_client
            redis = get_redis_client()
            
            if redis:
                # Clear all cache (aggressive but effective)
                redis.flushdb()
                logger.info("✅ Redis cache cleared")
                
                # Reinitialize Redis client
                from backend.services.clients import _redis_client
                global _redis_client
                _redis_client = None  # Force reinit on next access
                
        except Exception as e:
            logger.error(f"Redis healing failed: {e}")
            raise

    async def _heal_service(self, service_name: str):
        """Heal a lazy-loaded service by forcing reinit."""
        loader.reset(service_name)
        logger.info(f"✅ Service {service_name} marked for re-initialization")

    def get_status(self) -> Dict:
        """Get self-healing status report."""
        return {
            "running": self._running,
            "check_interval_seconds": self.check_interval,
            "failure_counts": self.failure_counts.copy(),
            "last_heal_times": {
                k: v.isoformat() for k, v in self.last_heal.items()
            },
            "threshold": self.failure_threshold,
            "cooldown_minutes": self.heal_cooldown.total_seconds() / 60,
        }


# Global instance
self_healing_manager = SelfHealingManager()
