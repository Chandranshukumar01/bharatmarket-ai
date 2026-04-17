"""E2E test fixtures - dependency injection core.

ZERO DUPLICATION PRINCIPLE:
- All setup happens in fixtures
- Tests contain ONLY assertions
- State factory provides API-based setup
"""

from .state_manager import StateManager

__all__ = ["StateManager"]
