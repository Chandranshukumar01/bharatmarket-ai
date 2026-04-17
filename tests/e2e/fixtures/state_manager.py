"""State transition tracker for deterministic test verification.

Validates that tests follow expected state machine.
"""

from enum import Enum, auto
from typing import Set, List, Dict


class SystemState(Enum):
    """System states - must match state transition table."""

    UNAUTHENTICATED = auto()
    AUTHENTICATED = auto()
    DASHBOARD_LOADED = auto()
    CAMPAIGN_FORM_OPEN = auto()
    CAMPAIGN_SUBMITTED = auto()
    CAMPAIGN_CREATED = auto()
    CAMPAIGN_EDITING = auto()
    ERROR_VALIDATION = auto()
    ERROR_TIMEOUT = auto()
    ERROR_AUTH = auto()
    OFFLINE_MODE = auto()
    DEGRADED_UX = auto()
    SESSION_TERMINATED = auto()


class StateManager:
    """Tracks state transitions to verify test coverage.

    CRITICAL: Transitions are identity-based on (state + cause) → next_state.
    Same target state with different cause = DIFFERENT transition.
    """

    def __init__(self):
        # Transitions stored as: (from_state, action_cause, to_state)
        # This ensures T7a (success_response→S5) != T7b (retry_success→S5)
        self.transitions: Set[tuple] = set()
        self.current_state: SystemState = SystemState.UNAUTHENTICATED
        self.path: List[SystemState] = [SystemState.UNAUTHENTICATED]
        self.transition_log: List[dict] = []

    def transition(self, action_cause: str, new_state: SystemState) -> None:
        """Record a state transition with cause-based identity.

        Args:
            action_cause: The action AND cause that triggered transition
                         Examples: "process_success", "retry_request", "timeout_occurs"
            new_state: The resulting state

        Note:
            (S4, "process_success", S5) != (S4, "retry_success", S5)
            These are mathematically distinct transitions.
        """
        transition_key = (self.current_state, action_cause, new_state)
        self.transitions.add(transition_key)

        # Log for debugging
        self.transition_log.append(
            {
                "from": self.current_state.name,
                "cause": action_cause,
                "to": new_state.name,
                "unique_key": f"{self.current_state.name}:{action_cause}:{new_state.name}",
            }
        )

        self.current_state = new_state
        self.path.append(new_state)

    def assert_state(self, expected: SystemState) -> None:
        """Assert current state matches expected."""
        assert self.current_state == expected, (
            f"State mismatch: expected {expected.name}, got {self.current_state.name}\n"
            f"Path: {' -> '.join(s.name for s in self.path)}"
        )

    def get_path(self) -> str:
        """Get human-readable state path."""
        return " -> ".join(s.name for s in self.path)

    def verify_transition_coverage(self, required: Set[tuple] = None) -> Dict[str, any]:
        """Verify that required transitions were covered.

        Returns coverage report.
        """
        if required is None:
            required = self._get_required_transitions()

        covered = self.transitions & required
        missing = required - self.transitions

        return {
            "total_required": len(required),
            "covered": len(covered),
            "missing": len(missing),
            "coverage_pct": len(covered) / len(required) * 100 if required else 100,
            "missing_transitions": missing,
        }

    def _get_required_transitions(self) -> Set[tuple]:
        """Define required transitions for full coverage.

        Each transition is (from_state, action_cause, to_state).
        Different causes to same target = different transitions.
        """
        return {
            # Critical path
            (SystemState.UNAUTHENTICATED, "login_valid", SystemState.AUTHENTICATED),
            (
                SystemState.AUTHENTICATED,
                "navigate_dashboard",
                SystemState.DASHBOARD_LOADED,
            ),
            (
                SystemState.DASHBOARD_LOADED,
                "open_campaign_form",
                SystemState.CAMPAIGN_FORM_OPEN,
            ),
            (
                SystemState.CAMPAIGN_FORM_OPEN,
                "submit_form_valid",
                SystemState.CAMPAIGN_SUBMITTED,
            ),
            (
                SystemState.CAMPAIGN_SUBMITTED,
                "process_success",
                SystemState.CAMPAIGN_CREATED,
            ),
            (SystemState.CAMPAIGN_CREATED, "logout", SystemState.SESSION_TERMINATED),
            # Error paths
            (SystemState.UNAUTHENTICATED, "login_invalid", SystemState.ERROR_AUTH),
            (SystemState.ERROR_AUTH, "retry_login_valid", SystemState.AUTHENTICATED),
            (
                SystemState.CAMPAIGN_FORM_OPEN,
                "submit_form_invalid",
                SystemState.ERROR_VALIDATION,
            ),
            (
                SystemState.ERROR_VALIDATION,
                "correct_input",
                SystemState.CAMPAIGN_SUBMITTED,
            ),
            (
                SystemState.CAMPAIGN_SUBMITTED,
                "timeout_occurs",
                SystemState.ERROR_TIMEOUT,
            ),
            (
                SystemState.ERROR_TIMEOUT,
                "retry_request",
                SystemState.CAMPAIGN_SUBMITTED,
            ),  # T14
            (
                SystemState.CAMPAIGN_SUBMITTED,
                "retry_then_success",
                SystemState.CAMPAIGN_CREATED,
            ),  # T7b
            # Lifecycle
            (
                SystemState.CAMPAIGN_CREATED,
                "edit_campaign",
                SystemState.CAMPAIGN_EDITING,
            ),
            (
                SystemState.CAMPAIGN_EDITING,
                "save_changes",
                SystemState.CAMPAIGN_CREATED,
            ),
            (
                SystemState.CAMPAIGN_CREATED,
                "delete_campaign",
                SystemState.DASHBOARD_LOADED,
            ),
            # Network
            (
                SystemState.DASHBOARD_LOADED,
                "network_disconnect",
                SystemState.OFFLINE_MODE,
            ),
            (
                SystemState.OFFLINE_MODE,
                "retry_connection",
                SystemState.DASHBOARD_LOADED,
            ),
            # Degraded (NEW - previously missing)
            (
                SystemState.DASHBOARD_LOADED,
                "high_load_detected",
                SystemState.DEGRADED_UX,
            ),
            (
                SystemState.DEGRADED_UX,
                "continue_degraded",
                SystemState.CAMPAIGN_CREATED,
            ),
        }
