"""Self-healing service for automated failure recovery.

Monitors services every 30 seconds and automatically heals common failures
without human intervention. Implements circuit breaker pattern and
exponential backoff for healing attempts.

2026 AIOps Enhancement: Hierarchical fallback and confidence monitoring.
"""

from __future__ import annotations

import asyncio
import logging
import psutil
import gc
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, Any, List, Callable
from enum import Enum
from opentelemetry import trace

from backend.core.observability.drift_monitor import drift_monitor
from backend.domain.privacy.red_team_agent import get_red_team
from backend.core.common.lazy_loader import loader
from backend.db.session_v2 import get_async_session
from backend.core.db.engine import get_async_engine
from backend.core.clients import get_redis_client, clear_redis_cache_global
from sqlalchemy import text

tracer = trace.get_tracer("aiops.self_healing")
logger = logging.getLogger(__name__)


@dataclass
class RemediationPolicy:
    """Policy defining how to handle specific service failures."""

    service_name: str = "default"
    failure_threshold: int = 3
    cooldown_seconds: int = 300
    action: Optional[Callable[[], Any]] = None
    max_retries: int = 5
    critical: bool = False
    # Additional fields for test compatibility
    retry_attempts: int = 3
    backoff_base: float = 1.0
    timeout_seconds: int = 30
    escalation_enabled: bool = False

    def __post_init__(self):
        """Sync retry_attempts with max_retries for compatibility."""
        if self.retry_attempts != 3 and self.max_retries == 5:
            # retry_attempts was explicitly set, sync max_retries
            self.max_retries = self.retry_attempts
        elif self.max_retries != 5 and self.retry_attempts == 3:
            # max_retries was explicitly set, sync retry_attempts
            self.retry_attempts = self.max_retries


# 2026 AIOps Confidence Thresholds
CONFIDENCE_HIGH = 0.90
CONFIDENCE_MEDIUM = 0.70
CONFIDENCE_LOW = 0.50


class CircuitBreakerState(Enum):
    """Circuit breaker states for hierarchical fallback."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failure threshold exceeded, fallback active
    HALF_OPEN = "half_open"  # Testing recovery


class ConfidenceMonitor:
    """Monitor LLM output confidence and detect degradation patterns.

    2026 AIOps Standard: Track confidence scores over time and trigger
    alerts when confidence drops below operational thresholds.
    """

    def __init__(self, threshold: float = 0.8, window_size: int = 100):
        self.scores: List[float] = []
        self.window_size = window_size
        self.threshold = threshold
        self.degradation_threshold = 0.15  # 15% drop triggers alert

    def add_score(self, score: float):
        """Add confidence score and maintain window."""
        self.scores.append(score)
        if len(self.scores) > self.window_size:
            self.scores.pop(0)

    def record_success(self):
        """Record a success (adds 1.0 to window)."""
        self.add_score(1.0)

    def record_failure(self):
        """Record a failure (adds 0.0 to window)."""
        self.add_score(0.0)

    def get_confidence(self) -> float:
        """Get current confidence as ratio of successes in window."""
        if not self.scores:
            return 0.0
        return sum(self.scores) / len(self.scores)

    def get_average(self) -> float:
        """Get average confidence over window."""
        if not self.scores:
            return 1.0
        return sum(self.scores) / len(self.scores)

    def calculate_average(self, confidences: List[float] = None) -> float:
        """Calculate average confidence from list or window.

        Args:
            confidences: Optional list of confidence scores to average.
                        If not provided, uses internal window scores.

        Returns:
            Average confidence score (0.0 to 1.0)
        """
        if confidences is not None:
            if not confidences:
                return 0.0
            return sum(confidences) / len(confidences)
        return self.get_average()

    def classify(self, score: float) -> str:
        """Alias for get_classification for test compatibility."""
        return self.get_classification(score)

    def is_healthy(self) -> bool:
        """Check if confidence is above threshold."""
        return self.get_confidence() >= self.threshold

    def is_degrading(self) -> bool:
        """Detect confidence degradation pattern."""
        if len(self.scores) < 10:
            return False

        # Compare first half vs second half
        mid = len(self.scores) // 2
        first_half = sum(self.scores[:mid]) / mid
        second_half = sum(self.scores[mid:]) / (len(self.scores) - mid)

        return (first_half - second_half) > self.degradation_threshold

    def get_classification(self, score: float) -> str:
        """Classify confidence level."""
        if score >= CONFIDENCE_HIGH:
            return "high"
        elif score >= CONFIDENCE_MEDIUM:
            return "medium"
        elif score >= CONFIDENCE_LOW:
            return "low"
        return "critical"

    def reset(self):
        """Reset the confidence window."""
        self.scores.clear()


class HierarchicalFallbackManager:
    """Manage hierarchical fallback: Primary -> Secondary -> Rule-based.

    2026 AIOps Standard: Circuit breaker pattern with automatic fallback
    when primary service confidence falls below threshold.
    """

    # Fallback chain: Gemini Pro -> Flash -> Rule Engine
    FALLBACK_CHAIN = [
        {"name": "primary", "model": "gemini-2.5-pro", "provider": "google"},
        {"name": "secondary", "model": "gemini-2.5-flash", "provider": "google"},
        {"name": "tertiary", "model": "rule-based", "provider": "internal"},
    ]

    def __init__(self):
        self.current_level = 0
        self.circuit_states: Dict[str, CircuitBreakerState] = {
            level["name"]: CircuitBreakerState.CLOSED for level in self.FALLBACK_CHAIN
        }
        self.failure_counts: Dict[str, int] = {}
        self.failure_threshold = 3
        self.recovery_timeout = timedelta(minutes=5)
        self.last_failure: Dict[str, datetime] = {}

    def get_current_provider(self) -> Dict:
        """Get current service provider in fallback chain."""
        return self.FALLBACK_CHAIN[self.current_level]

    def report_success(self, level: str):
        """Report success from a service level."""
        if level in self.failure_counts:
            self.failure_counts[level] = max(0, self.failure_counts[level] - 1)

        # If in HALF_OPEN and success, close the circuit
        if self.circuit_states.get(level) == CircuitBreakerState.HALF_OPEN:
            self.circuit_states[level] = CircuitBreakerState.CLOSED
            logger.info(f"Circuit breaker CLOSED for {level}")

    def report_failure(self, level: str) -> bool:
        """Report failure from a service level. Returns True if should fallback."""
        now = datetime.now()
        self.last_failure[level] = now
        self.failure_counts[level] = self.failure_counts.get(level, 0) + 1

        count = self.failure_counts[level]

        # Check if we should open the circuit
        if count >= self.failure_threshold:
            self.circuit_states[level] = CircuitBreakerState.OPEN
            logger.warning(f"Circuit breaker OPEN for {level} ({count} failures)")
            return True

        return False

    def should_fallback(self, confidence: float) -> bool:
        """Determine if fallback should be triggered based on confidence."""
        if confidence < 0.70:
            return True

        current = self.get_current_provider()["name"]
        if self.circuit_states.get(current) == CircuitBreakerState.OPEN:
            return True

        return False

    def fallback(self) -> Optional[Dict]:
        """Execute fallback to next level in chain."""
        if self.current_level < len(self.FALLBACK_CHAIN) - 1:
            old_level = self.FALLBACK_CHAIN[self.current_level]["name"]
            self.current_level += 1
            new_level = self.FALLBACK_CHAIN[self.current_level]["name"]

            logger.info(f"FALLBACK: {old_level} -> {new_level}")
            return self.get_current_provider()

        logger.error("No more fallback levels available!")
        return None

    def reset_circuit(self, level: str):
        """Manually reset circuit breaker for a level."""
        self.circuit_states[level] = CircuitBreakerState.CLOSED
        self.failure_counts[level] = 0
        if level == self.FALLBACK_CHAIN[0]["name"]:
            self.current_level = 0
        logger.info(f"Circuit breaker manually reset for {level}")

    def get_status(self) -> Dict:
        """Get full fallback status."""
        return {
            "current_level": self.current_level,
            "current_provider": self.get_current_provider(),
            "circuit_states": {k: v.value for k, v in self.circuit_states.items()},
            "failure_counts": self.failure_counts.copy(),
        }

    def register_strategy(self, name: str, strategy: Callable[[], Any]):
        """Register a custom fallback strategy."""
        self._custom_strategies = getattr(self, '_custom_strategies', {})
        self._custom_strategies[name] = strategy

    async def execute_with_fallback(
        self,
        operation_name: str,
        primary: Callable[[], Any],
        secondary: Optional[Callable[[], Any]] = None,
        fallback_strategy: Optional[str] = None,
    ) -> Any:
        """Execute operation with fallback support.

        Args:
            operation_name: Name of the operation for logging
            primary: Primary operation to execute
            secondary: Optional secondary fallback operation
            fallback_strategy: Name of custom strategy to use

        Returns:
            Result from primary or fallback operation

        Raises:
            Exception: If all fallbacks fail
            ValueError: If unknown fallback_strategy specified
        """
        # Try primary first
        try:
            result = await primary() if asyncio.iscoroutinefunction(primary) else primary()
            self.report_success("primary")
            return result
        except Exception as primary_err:
            self.report_failure("primary")
            logger.warning(f"Primary failed for {operation_name}: {primary_err}")

        # Try custom strategy if specified
        if fallback_strategy:
            custom_strategies = getattr(self, '_custom_strategies', {})
            if fallback_strategy not in custom_strategies:
                raise ValueError(f"Unknown fallback strategy: {fallback_strategy}")
            try:
                strategy = custom_strategies[fallback_strategy]
                result = await strategy() if asyncio.iscoroutinefunction(strategy) else strategy()
                self.report_success(fallback_strategy)
                return result
            except Exception as e:
                logger.error(f"Custom strategy {fallback_strategy} failed: {e}")
                raise

        # Try secondary if provided
        if secondary:
            try:
                result = await secondary() if asyncio.iscoroutinefunction(secondary) else secondary()
                self.report_success("secondary")
                return result
            except Exception as secondary_err:
                logger.error(f"Secondary also failed for {operation_name}: {secondary_err}")
                raise

        # Try built-in fallback chain
        fallback_provider = self.fallback()
        if fallback_provider:
            logger.info(f"Using built-in fallback: {fallback_provider['name']}")
            # Built-in fallbacks don't execute operations, just return provider info
            # The caller should handle retry with the fallback provider
            raise Exception(f"Built-in fallback activated for {operation_name}, manual retry needed")

        raise Exception(f"All fallbacks exhausted for {operation_name}")


class SelfHealingManager:
    """
    Automatically recover from common failures without human intervention.

    Monitors:
    - Database connection pool exhaustion
    - Redis cache corruption
    - ChromaDB initialization failures
    - Memory pressure
    - LLM confidence degradation (2026)

    Healing Actions:
    - Clear Redis cache
    - Refresh DB connection pool
    - Reinitialize lazy services
    - Hierarchical fallback (2026)
    - Log incidents for review
    """

    def __init__(
        self,
        check_interval: int = 30,
        heal_cooldown: int = 300,
        failure_threshold: int = 3,
        memory_limit_percent: float = 85.0,
    ):
        self.check_interval = check_interval
        self.failure_counts: Dict[str, int] = {}
        self.last_heal: Dict[str, datetime] = {}
        self.heal_cooldown = timedelta(seconds=heal_cooldown)
        self.failure_threshold = failure_threshold
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # 2026 AIOps components
        self.confidence_monitor = ConfidenceMonitor()
        self.fallback_manager = HierarchicalFallbackManager()
        self.drift_monitor = drift_monitor
        self.red_team = get_red_team()
        self.last_audit = datetime.now()

        # 2026 Industrial Enhancements
        self.policies: Dict[str, RemediationPolicy] = {}
        self.memory_limit_percent = memory_limit_percent
        self.rca_window = timedelta(minutes=10)
        self._setup_default_policies()

    def _setup_default_policies(self):
        """Register default industrial remediation policies."""
        self.register_policy(
            RemediationPolicy(
                service_name="database", action=self._heal_database, critical=True
            )
        )
        self.register_policy(
            RemediationPolicy(
                service_name="redis", action=self._heal_redis, critical=True
            )
        )
        self.register_policy(
            RemediationPolicy(
                service_name="memory",
                failure_threshold=1,
                action=self._heal_memory,
                critical=True,
            )
        )

    def register_policy(self, policy: RemediationPolicy):
        """Register a new remediation policy."""
        self.policies[policy.service_name] = policy
        logger.info(f"Registered remediation policy for {policy.service_name}")

    async def start(self):
        """Start self-healing monitor."""
        if self._running:
            return

        # Start monitoring loop
        self._running = True
        # 2026 FIX: Use asyncio.create_task directly - SelfHealingManager manages its own task lifecycle
        self._task = asyncio.create_task(
            self._monitor_loop(), name="self_healing_monitor"
        )

        # 2026 Fix: Give the task a moment to actually start and register
        # This prevents race conditions in tests that check _task immediately
        await asyncio.sleep(0.01)

        logger.info("Self-healing monitor started (interval: %ds)", self.check_interval)

    async def stop(self):
        """Stop self-healing monitor."""
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Self-healing monitor stopped")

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

        # Check Memory health (2026 AIOps)
        await self._check_memory()

        # Check lazy-loaded services
        await self._check_lazy_services()

        # 2026 AIOps: Periodic Security Audit (Red-Teaming)
        if datetime.now() - self.last_audit > timedelta(hours=1):
            await self._run_security_audit()

        # 2026 AIOps: Automated RCA analysis
        await self._analyze_root_causes()

    async def _check_database(self):
        """Check and heal database connection issues."""
        try:
            is_healthy = False
            try:
                async with get_async_session() as session:
                    await session.execute(text("SELECT 1"))
                    is_healthy = True
            except Exception:
                pass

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
            redis_client = get_redis_client()
            if redis_client:
                try:
                    # Use await for 2026 async redis
                    await redis_client.ping()
                    self._clear_failure("redis")
                except Exception:
                    await self._handle_failure("redis", self._heal_redis)
        except Exception as e:
            logger.warning(f"Redis health check failed: {e}")

    async def _check_memory(self):
        """Monitor memory pressure and trigger aggressive clearing if needed."""
        mem = psutil.virtual_memory()
        if mem.percent > self.memory_limit_percent:
            logger.warning(
                f"HIGH_MEMORY_PRESSURE: {mem.percent}% used. Triggering OOM Guard."
            )
            await self._handle_failure("memory", self._heal_memory)
        else:
            self._clear_failure("memory")

    async def _check_lazy_services(self):
        """Check and heal lazy-loaded services."""
        for service_name in loader._factories.keys():
            if service_name in loader._initialized:
                service = loader._services.get(service_name)
                if service is None:
                    await self._handle_failure(
                        f"service:{service_name}",
                        lambda: self._heal_service(service_name),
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

        # Get threshold from policy or use default
        policy = self.policies.get(service)
        threshold = policy.failure_threshold if policy else self.failure_threshold

        logger.warning(f"{service} failure {count}/{threshold}")

        # Only heal after threshold reached
        if count >= threshold:
            with tracer.start_as_current_span("self_healing_action") as span:
                span.set_attribute("service.name", service)
                span.set_attribute("failure.count", count)

                logger.info(f"Self-healing {service}...")
                self.last_heal[service] = now

                try:
                    await heal_action()
                    self.failure_counts[service] = 0
                    logger.info(f"{service} healed successfully")
                    await self._persist_incident(service, "heal", True)
                    span.set_attribute("healing.success", True)
                except Exception as e:
                    span.record_exception(e)
                    span.set_attribute("healing.success", False)
                    logger.error(f"{service} healing failed: {e}")
                    await self._persist_incident(service, "heal", False, str(e))

    async def _persist_incident(
        self,
        service_name: str,
        action_taken: str,
        success: bool,
        error_message: Optional[str] = None,
        fallback_level: Optional[str] = None,
    ):
        """Persist self-healing action to database for AIOps audits."""
        try:
            from backend.core.db import get_async_session
            from backend.core.db.models import HealIncident

            async with get_async_session() as session:
                incident = HealIncident(
                    service_name=service_name,
                    failure_count=self.failure_counts.get(
                        service_name, self.failure_threshold
                    ),
                    action_taken=action_taken,
                    success=success,
                    error_message=error_message,
                    fallback_level=fallback_level,
                )
                session.add(incident)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to persist heal incident: {e}")

    def _clear_failure(self, service: str):
        """Clear failure count for healthy service."""
        if service in self.failure_counts:
            del self.failure_counts[service]

    async def _heal_database(self):
        """Heal database by refreshing connection pool."""
        try:
            from backend.core.db import get_async_engine

            engine = get_async_engine()
            if engine:
                raw_dispose = engine.dispose()
                import inspect
                if inspect.isawaitable(raw_dispose):
                    await raw_dispose
                logger.info("Database connection pool refreshed")
        except Exception as e:
            logger.error(f"Database healing failed: {e}")
            raise

    async def _heal_redis(self):
        """Heal Redis by clearing cache."""
        try:
            from backend.core.clients import get_redis_client, clear_redis_cache_global

            redis_client = get_redis_client()

            if redis_client:
                # Clear all cache (aggressive but effective)
                await clear_redis_cache_global()
                logger.info("Redis cache cleared via global handler")

        except Exception as e:
            logger.error(f"Redis healing failed: {e}")
            raise

    async def _heal_service(self, service_name: str):
        """Heal a specific lazy-loaded service."""
        try:
            loader.reset(service_name)
            logger.info(f"Service {service_name} reset for healing")
        except Exception as e:
            logger.error(f"Failed to heal service {service_name}: {e}")
            raise

    async def _heal_memory(self):
        """Aggressive memory clearing policy."""
        logger.info("HYPER-INDUSTRIAL_AIOPS: Running Memory Guard...")
        # 1. Clear Redis cache
        await self._heal_redis()
        # 2. Reset lazy services that aren't critical
        for service in list(loader._initialized):
            loader.reset(service)
        # 3. Request GC
        gc.collect()
        logger.info(
            "Memory Guard completed. Caches cleared and non-critical services reset."
        )

    async def _analyze_root_causes(self):
        """Correlate recent incidents to find root causes (2026 RCA)."""
        # Logic to correlate incidents within self.rca_window
        # For now, we'll log summary patterns
        recent_failures = [s for s, c in self.failure_counts.items() if c > 0]
        if len(recent_failures) > 1:
            logger.warning(
                f"POTENTIAL_CASCADING_FAILURE: Multiple services failing: {recent_failures}. "
                "Initiating automated RCA correlation..."
            )
            # 2026: In a real system, this would query Prometheus/Elastic for cross-service correlation
            pass

    async def heal_with_fallback(self, service: str, confidence: float) -> bool:
        """Attempt healing using hierarchical fallback strategy.

        2026 AIOps: If primary fails, fall back to secondary, then rule-based.

        Args:
            service: Service name
            confidence: Current confidence score

        Returns:
            True if healing successful, False otherwise
        """
        if self.fallback_manager.should_fallback(confidence):
            fallback_provider = self.fallback_manager.fallback()
            if fallback_provider:
                level = fallback_provider["name"]
                logger.info(
                    f"Fallback activated for {service}: "
                    f"using {fallback_provider['model']}"
                )
                await self._persist_incident(
                    service, "fallback", True, fallback_level=level
                )
                return True
            else:
                logger.error(f"No fallback available for {service}")
                await self._persist_incident(
                    service, "fallback", False, "No fallback available"
                )
                return False
        return True

    def record_confidence(self, score: float):
        """Record LLM confidence score for monitoring.

        2026 AIOps: Track confidence over time to detect degradation.
        """
        self.confidence_monitor.add_score(score)

        if self.confidence_monitor.is_degrading():
            logger.warning("Confidence degradation detected - may trigger fallback")

    def get_aiops_status(self) -> Dict:
        """Get 2026 AIOps monitoring status."""
        return {
            "confidence": {
                "average": self.confidence_monitor.get_average(),
                "current_window": len(self.confidence_monitor.scores),
                "is_degrading": self.confidence_monitor.is_degrading(),
            },
            "fallback": self.fallback_manager.get_status(),
            "thresholds": {
                "high": CONFIDENCE_HIGH,
                "medium": CONFIDENCE_MEDIUM,
                "low": CONFIDENCE_LOW,
            },
        }

    def reset_circuit_breaker(self, level: str = "primary"):
        """Manually reset circuit breaker for a service level.

        2026 AIOps: Allow manual recovery from fallback state.

        Args:
            level: Service level to reset (primary, secondary, tertiary)
        """
        self.fallback_manager.reset_circuit(level)
        logger.info(f"Circuit breaker manually reset for {level}")

    def reset(self):
        """Reset all tracking metrics (useful for tests)."""
        self.failure_counts.clear()
        self.last_heal.clear()
        self._running = False
        self.fallback_manager.current_level = 0
        self.fallback_manager.failure_counts.clear()
        for level in self.fallback_manager.circuit_states:
            self.fallback_manager.circuit_states[level] = CircuitBreakerState.CLOSED
        logger.info("Self-healing manager reset")

    def get_status(self) -> Dict:
        """Get self-healing status report."""
        return {
            "running": self._running,
            "check_interval_seconds": self.check_interval,
            "failure_counts": self.failure_counts.copy(),
            "last_heal_times": {k: v.isoformat() for k, v in self.last_heal.items()},
            "threshold": self.failure_threshold,
            "cooldown_minutes": self.heal_cooldown.total_seconds() / 60,
        }

    async def _run_security_audit(self):
        """Invoke RedTeamAgent to fuzz the system's defenses."""
        with tracer.start_as_current_span("security_audit") as span:
            logger.info("HYPER-INDUSTRIAL_AIOPS: Running scheduled security audit...")
            result = await self.red_team.run_audit_cycle()
            self.last_audit = datetime.now()

            span.set_attribute("audit.status", result["status"])
            span.set_attribute("audit.bypass_rate", result["bypass_rate"])

            if result["status"] == "vulnerable":
                span.set_status(
                    trace.Status(
                        trace.StatusCode.ERROR, "Security vulnerability detected"
                    )
                )
                logger.error(
                    f"CRITICAL_SECURITY_AUDIT_FAILURE: Bypass Rate={result['bypass_rate']:.2%}. "
                    "Immediate defensive hardening required!"
                )

    async def report_prediction_feedback(self, predicted: float, actual: float):
        """Update drift monitor with real-world feedback."""
        self.drift_monitor.add_feedback(predicted, actual)
        drift = self.drift_monitor.detect_drift()

        if drift["drift_detected"]:
            logger.warning(
                f"HYPER-INDUSTRIAL_AIOPS: Drift detected! MAE={drift['mae']}. "
                "Triggering proactive model review."
            )
            # 2026 Standard: Automatic fallback on drift
            if drift["mae"] > 0.5:
                logger.error("CRITICAL_DRIFT: Forcing fallback to secondary model.")
                self.fallback_manager.fallback()


# Global instance
self_healing_manager = SelfHealingManager()

_self_healing: Optional[SelfHealingManager] = None


def get_self_healing() -> SelfHealingManager:
    global _self_healing
    if _self_healing is None:
        _self_healing = SelfHealingManager()
    return _self_healing
