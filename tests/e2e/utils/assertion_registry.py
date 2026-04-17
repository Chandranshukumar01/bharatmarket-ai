"""Assertion Registry - Semantic Deduplication Engine.

PREVENTS semantic assertion duplication by design.
Each business intent can only be asserted once.

Usage:
    registry = AssertionRegistry()
    registry.register("USER_AUTHENTICATED")  # ✅ OK
    registry.register("USER_AUTHENTICATED")  # ❌ RAISES - duplicate
"""

import hashlib
from typing import Set, Optional


class DuplicateAssertionError(Exception):
    """Raised when duplicate business intent is detected."""
    pass


class AssertionRegistry:
    """Global assertion registry for semantic deduplication."""
    
    # Class-level registry persists across test instances
    _global_seen: Set[str] = set()
    _test_assertions: dict = {}
    
    def __init__(self, test_name: Optional[str] = None):
        self.test_name = test_name
        self.local_seen: Set[str] = set()
    
    def register(self, business_intent: str) -> str:
        """Register an assertion by its business intent.
        
        Args:
            business_intent: Semantic meaning of the assertion
                            Examples: "USER_AUTHENTICATED", "CAMPAIGN_CREATED"
        
        Returns:
            Hash key for the assertion
            
        Raises:
            DuplicateAssertionError: If this intent was already registered
        """
        # Normalize intent
        normalized = business_intent.upper().strip()
        key = hashlib.sha256(normalized.encode()).hexdigest()[:16]
        
        # Check global duplication
        if key in AssertionRegistry._global_seen:
            # Check if it's the same test (allow re-assertion in same test for idempotency)
            if key not in self.local_seen:
                raise DuplicateAssertionError(
                    f"Duplicate assertion detected: '{business_intent}'\n"
                    f"Hash: {key}\n"
                    f"This business outcome is already asserted in another test.\n"
                    f"Choose a different assertion or merge tests."
                )
        
        # Register
        AssertionRegistry._global_seen.add(key)
        self.local_seen.add(key)
        
        if self.test_name:
            if self.test_name not in AssertionRegistry._test_assertions:
                AssertionRegistry._test_assertions[self.test_name] = set()
            AssertionRegistry._test_assertions[self.test_name].add(normalized)
        
        return key
    
    def assert_unique(self, business_intent: str) -> None:
        """Convenience method: assert and raise if duplicate."""
        self.register(business_intent)
    
    @classmethod
    def get_coverage_report(cls) -> dict:
        """Get assertion coverage report."""
        return {
            "total_unique_assertions": len(cls._global_seen),
            "assertions_by_test": {
                test: list(assertions) 
                for test, assertions in cls._test_assertions.items()
            }
        }
    
    @classmethod
    def reset(cls) -> None:
        """Reset registry (use between test sessions)."""
        cls._global_seen.clear()
        cls._test_assertions.clear()


# Predefined business intents for BharatMarket AI
class BusinessIntents:
    """Canonical business intents - prevents string typos."""
    
    # Auth
    USER_AUTHENTICATED = "USER_AUTHENTICATED"
    AUTH_ERROR_DISPLAYED = "AUTH_ERROR_DISPLAYED"
    AUTH_RECOVERY_SUCCESS = "AUTH_RECOVERY_SUCCESS"
    
    # Campaign
    CAMPAIGN_FORM_OPENED = "CAMPAIGN_FORM_OPENED"
    CAMPAIGN_SUBMITTED = "CAMPAIGN_SUBMITTED"
    CAMPAIGN_CREATED = "CAMPAIGN_CREATED"
    CAMPAIGN_RESULTS_VISIBLE = "CAMPAIGN_RESULTS_VISIBLE"
    
    # Validation
    VALIDATION_ERROR_SHOWN = "VALIDATION_ERROR_SHOWN"
    VALIDATION_CORRECTED = "VALIDATION_CORRECTED"
    
    # Timeout
    TIMEOUT_DETECTED = "TIMEOUT_DETECTED"
    TIMEOUT_RECOVERED = "TIMEOUT_RECOVERED"
    SLA_MET = "SLA_MET"
    
    # Network
    OFFLINE_MODE_DETECTED = "OFFLINE_MODE_DETECTED"
    OFFLINE_RECOVERED = "OFFLINE_RECOVERED"
    
    # Degraded
    DEGRADED_MODE_ENTERED = "DEGRADED_MODE_ENTERED"
    DEGRADED_SLA_MET = "DEGRADED_SLA_MET"
    
    # Lifecycle
    EDIT_MODE_ACTIVATED = "EDIT_MODE_ACTIVATED"
    EDIT_PERSISTED = "EDIT_PERSISTED"
    CAMPAIGN_DELETED = "CAMPAIGN_DELETED"
    
    # Navigation
    DASHBOARD_LOADED = "DASHBOARD_LOADED"
    URL_REDIRECTED = "URL_REDIRECTED"
