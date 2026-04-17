"""Quality Control Plane - Central Decision System

Industry Pattern: Google SRE Control Plane + Netflix Quality Gates
Coordinates testing, validation, and monitoring into unified decisions.
Implements policy-based responses to quality violations.
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime, timedelta
import asyncio
import logging


logger = logging.getLogger(__name__)


class SystemMode(Enum):
    """System operating modes based on quality health."""
    NORMAL = auto()          # All systems healthy
    DEGRADED = auto()        # Some components impaired  
    EMERGENCY = auto()       # Critical failures
    MAINTENANCE = auto()     # Planned maintenance


class ActionType(Enum):
    """Actions the control plane can take."""
    NONE = auto()
    ALERT = auto()
    WARN = auto()
    BLOCK_RELEASE = auto()
    ROLLBACK = auto()
    FALLBACK_MODEL = auto()
    SCALE_UP = auto()
    SCALE_DOWN = auto()
    HUMAN_REVIEW = auto()
    AUTO_REMEDIATE = auto()


@dataclass
class QualityViolation:
    """A detected quality violation."""
    component: str
    violation_type: str
    severity: str  # critical, high, medium, low
    description: str
    timestamp: datetime
    metrics: Dict[str, float] = field(default_factory=dict)
    suggested_action: ActionType = ActionType.NONE


@dataclass  
class ControlDecision:
    """Decision made by control plane."""
    violation: QualityViolation
    action: ActionType
    reason: str
    executed_at: datetime
    success: bool = False
    human_required: bool = False
    execution_details: Dict[str, Any] = field(default_factory=dict)


class AlertRouter:
    """Route alerts to appropriate channels."""
    
    def __init__(self):
        self.channels: List[Callable[[str, str], None]] = []
        self.alert_history: List[Dict] = []
    
    def register_channel(self, channel: Callable[[str, str], None]):
        """Register an alert channel (e.g., Slack, PagerDuty, email)."""
        self.channels.append(channel)
    
    async def send_alert(self, message: str, severity: str, require_ack: bool = False):
        """Send alert to all registered channels."""
        alert_record = {
            "message": message,
            "severity": severity,
            "timestamp": datetime.now(),
            "require_ack": require_ack,
            "acked": False
        }
        self.alert_history.append(alert_record)
        
        for channel in self.channels:
            try:
                channel(message, severity)
            except Exception as e:
                logger.error(f"Failed to send alert via channel: {e}")
        
        logger.warning(f"ALERT [{severity}]: {message}")
    
    async def send_warning(self, message: str):
        """Send non-critical warning."""
        await self.send_alert(message, "warning")
    
    async def send_notification(self, message: str):
        """Send informational notification."""
        await self.send_alert(message, "info")


class QualityStateMachine:
    """State machine for quality-based decisions."""
    
    # Decision matrix: (severity, violation_type) -> action
    ACTION_MATRIX = {
        ("critical", "prediction_drift"): ActionType.ROLLBACK,
        ("critical", "data_drift"): ActionType.BLOCK_RELEASE,
        ("critical", "slo_violation"): ActionType.ALERT,
        ("critical", "system_failure"): ActionType.ROLLBACK,
        ("high", "confidence_degradation"): ActionType.FALLBACK_MODEL,
        ("high", "anomaly_detected"): ActionType.HUMAN_REVIEW,
        ("high", "latency_spike"): ActionType.SCALE_UP,
        ("medium", "cache_degradation"): ActionType.WARN,
        ("medium", "latency_spike"): ActionType.WARN,
        ("low", "minor_anomaly"): ActionType.NONE,
    }
    
    def determine_action(self, violation: QualityViolation) -> ActionType:
        """Determine action based on violation type and severity."""
        key = (violation.severity, violation.violation_type)
        action = self.ACTION_MATRIX.get(key, ActionType.WARN)
        
        # Critical violations always require human review for certain actions
        if violation.severity == "critical" and action in [
            ActionType.ROLLBACK, ActionType.BLOCK_RELEASE
        ]:
            return action
        
        return action
    
    def should_require_human(self, violation: QualityViolation, action: ActionType) -> bool:
        """Determine if human review is required."""
        if violation.severity == "critical":
            return True
        if action in [ActionType.ROLLBACK, ActionType.BLOCK_RELEASE, ActionType.HUMAN_REVIEW]:
            return True
        return False


class QualityControlPlane:
    """Central control plane for quality decisions.
    
    Coordinates all quality validation activities and makes
    policy-based decisions on system actions.
    
    Implemented as singleton - use get_instance() or direct instantiation
    to get the same instance.
    """
    
    _instance: Optional['QualityControlPlane'] = None
    _initialized = False
    
    def __new__(cls, check_interval_seconds: int = 60):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, check_interval_seconds: int = 60):
        # Only initialize once (singleton pattern)
        if QualityControlPlane._initialized:
            return
        QualityControlPlane._initialized = True
        
        self.current_mode = SystemMode.NORMAL
        self.check_interval = check_interval_seconds
        
        # Storage
        self.violations: List[QualityViolation] = []
        self.decisions: List[ControlDecision] = []
        self.policies: Dict[str, Callable[[], Optional[QualityViolation]]] = {}
        
        # Components
        self.state_machine = QualityStateMachine()
        self.alert_router = AlertRouter()
        
        # Runtime
        self._running = False
        self._task: Optional[asyncio.Task] = None
        
        logger.info("QualityControlPlane initialized")
    
    def register_policy(
        self, 
        name: str, 
        policy: Callable[[], Optional[QualityViolation]]
    ) -> None:
        """Register a quality policy.
        
        Args:
            name: Unique policy name
            policy: Callable that returns QualityViolation if check fails, None if OK
        """
        self.policies[name] = policy
        logger.info(f"Registered policy: {name}")
    
    def unregister_policy(self, name: str) -> None:
        """Remove a registered policy."""
        if name in self.policies:
            del self.policies[name]
            logger.info(f"Unregistered policy: {name}")
    
    @classmethod
    def reset_singleton(cls) -> None:
        """Reset singleton state for test isolation."""
        cls._instance = None
        cls._initialized = False
        logger.info("QualityControlPlane singleton reset for testing")
    
    async def evaluate_quality(self) -> List[QualityViolation]:
        """Run all quality checks and collect violations."""
        violations = []
        
        for name, policy in self.policies.items():
            try:
                violation = policy()
                if violation:
                    violations.append(violation)
                    logger.warning(f"Policy {name} detected violation: {violation.description}")
            except Exception as e:
                # Policy failure is itself a violation
                logger.error(f"Policy {name} failed: {e}")
                violations.append(QualityViolation(
                    component="control_plane",
                    violation_type="policy_failure",
                    severity="high",
                    description=f"Policy {name} failed: {e}",
                    timestamp=datetime.now(),
                    metrics={"error_count": 1},
                    suggested_action=ActionType.ALERT
                ))
        
        return violations
    
    async def make_decision(self, violation: QualityViolation) -> ControlDecision:
        """Make decision based on violation."""
        action = self.state_machine.determine_action(violation)
        human_required = self.state_machine.should_require_human(violation, action)
        
        decision = ControlDecision(
            violation=violation,
            action=action,
            reason=f"{violation.severity} severity: {violation.description}",
            executed_at=datetime.now(),
            success=False,
            human_required=human_required
        )
        
        return decision
    
    async def execute_decision(self, decision: ControlDecision) -> bool:
        """Execute the decided action."""
        action_handlers = {
            ActionType.ALERT: self._handle_alert,
            ActionType.WARN: self._handle_warn,
            ActionType.BLOCK_RELEASE: self._handle_block_release,
            ActionType.ROLLBACK: self._handle_rollback,
            ActionType.FALLBACK_MODEL: self._handle_fallback_model,
            ActionType.HUMAN_REVIEW: self._handle_human_review,
            ActionType.AUTO_REMEDIATE: self._handle_auto_remediate,
            ActionType.SCALE_UP: self._handle_scale_up,
            ActionType.SCALE_DOWN: self._handle_scale_down,
            ActionType.NONE: lambda d: True,  # No-op
        }
        
        handler = action_handlers.get(decision.action)
        if handler:
            try:
                success = await handler(decision)
                decision.success = success
                
                if success:
                    logger.info(f"Successfully executed action {decision.action}")
                else:
                    logger.warning(f"Action {decision.action} failed")
                    
                return success
            except Exception as e:
                decision.success = False
                logger.error(f"Action {decision.action} execution failed: {e}")
                await self.alert_router.send_alert(
                    f"Action {decision.action} failed: {e}",
                    severity="critical"
                )
                return False
        
        return True
    
    async def start(self):
        """Start control plane monitoring loop."""
        if self._running:
            logger.warning("Control plane already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("QualityControlPlane started")
    
    async def stop(self):
        """Stop control plane."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("QualityControlPlane stopped")
    
    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                start_time = datetime.now()
                
                # Evaluate quality
                violations = await self.evaluate_quality()
                
                # Make and execute decisions
                for violation in violations:
                    decision = await self.make_decision(violation)
                    await self.execute_decision(decision)
                    self.decisions.append(decision)
                    self.violations.append(violation)
                
                # Update system mode
                await self._update_system_mode()
                
                # Calculate sleep time
                elapsed = (datetime.now() - start_time).total_seconds()
                sleep_time = max(0, self.check_interval - elapsed)
                
                logger.debug(f"Quality check completed in {elapsed:.2f}s, sleeping {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)
                
            except Exception as e:
                logger.error(f"Control plane error: {e}")
                await self.alert_router.send_alert(
                    f"Control plane error: {e}",
                    severity="critical"
                )
                await asyncio.sleep(5)  # Shorter sleep on error
    
    async def _update_system_mode(self):
        """Update system mode based on recent violations."""
        # Look at recent decisions (last 10)
        recent_decisions = self.decisions[-10:] if len(self.decisions) >= 10 else self.decisions
        
        critical_count = sum(1 for d in recent_decisions 
                           if d.violation.severity == "critical")
        high_count = sum(1 for d in recent_decisions 
                        if d.violation.severity == "high")
        
        new_mode = self.current_mode
        
        if critical_count >= 3:
            new_mode = SystemMode.EMERGENCY
        elif critical_count >= 1 or high_count >= 3:
            new_mode = SystemMode.DEGRADED
        elif high_count == 0 and critical_count == 0:
            new_mode = SystemMode.NORMAL
        
        if new_mode != self.current_mode:
            logger.warning(f"System mode changed: {self.current_mode.name} -> {new_mode.name}")
            await self.alert_router.send_alert(
                f"System mode changed to {new_mode.name}",
                severity="high" if new_mode in [SystemMode.EMERGENCY, SystemMode.DEGRADED] else "info"
            )
            self.current_mode = new_mode
    
    # Action handlers
    async def _handle_alert(self, decision: ControlDecision) -> bool:
        """Handle ALERT action."""
        await self.alert_router.send_alert(
            decision.violation.description,
            severity=decision.violation.severity
        )
        return True
    
    async def _handle_warn(self, decision: ControlDecision) -> bool:
        """Handle WARN action."""
        await self.alert_router.send_warning(decision.violation.description)
        return True
    
    async def _handle_block_release(self, decision: ControlDecision) -> bool:
        """Handle BLOCK_RELEASE action."""
        await self.alert_router.send_alert(
            f"🚫 RELEASE BLOCKED: {decision.violation.description}",
            severity="critical"
        )
        # Would integrate with CI/CD here
        return True
    
    async def _handle_rollback(self, decision: ControlDecision) -> bool:
        """Handle ROLLBACK action."""
        await self.alert_router.send_alert(
            f"⏮️ INITIATING ROLLBACK: {decision.violation.description}",
            severity="critical"
        )
        # Would trigger actual rollback mechanism
        return True
    
    async def _handle_fallback_model(self, decision: ControlDecision) -> bool:
        """Handle FALLBACK_MODEL action."""
        await self.alert_router.send_alert(
            f"🔄 SWITCHING TO FALLBACK MODEL: {decision.violation.description}",
            severity="high"
        )
        # Would switch to fallback model
        return True
    
    async def _handle_human_review(self, decision: ControlDecision) -> bool:
        """Handle HUMAN_REVIEW action."""
        await self.alert_router.send_alert(
            f"👤 HUMAN REVIEW REQUIRED: {decision.violation.description}",
            severity="high",
            require_ack=True
        )
        # Would add to human review queue
        return True
    
    async def _handle_auto_remediate(self, decision: ControlDecision) -> bool:
        """Handle AUTO_REMEDIATE action."""
        logger.info(f"Attempting auto-remediation for: {decision.violation.description}")
        # Would implement auto-remediation logic
        return True
    
    async def _handle_scale_up(self, decision: ControlDecision) -> bool:
        """Handle SCALE_UP action."""
        await self.alert_router.send_notification(
            f"📈 SCALING UP: {decision.violation.description}"
        )
        # Would trigger auto-scaling
        return True
    
    async def _handle_scale_down(self, decision: ControlDecision) -> bool:
        """Handle SCALE_DOWN action."""
        await self.alert_router.send_notification(
            f"📉 SCALING DOWN: {decision.violation.description}"
        )
        # Would trigger scale-down
        return True
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status."""
        return {
            "mode": self.current_mode.name,
            "running": self._running,
            "policies_registered": len(self.policies),
            "total_violations": len(self.violations),
            "total_decisions": len(self.decisions),
            "recent_violations": [
                {
                    "component": v.component,
                    "type": v.violation_type,
                    "severity": v.severity,
                    "timestamp": v.timestamp.isoformat()
                }
                for v in self.violations[-5:]
            ]
        }
