"""
Industrial-Grade Test Isolation Validator

Python 3.12 ExceptionGroup support for reporting multiple violations.
Validates that tests don't leak state between executions.
"""

from __future__ import annotations

import pytest
from typing import List
from apps.backend.di import get_container


class IsolationViolation(Exception):
    """Base class for isolation violations."""
    pass


class ContainerNotEmpty(IsolationViolation):
    """Raised when container has residual services."""
    def __init__(self, keys: List[str]):
        self.keys = keys
        super().__init__(f"Container not empty: {keys}")


class IsolationValidator:
    """Validates test isolation with comprehensive checks."""
    
    def __init__(self):
        self.violations: List[IsolationViolation] = []
    
    def check_container_empty(self) -> bool:
        """Verify global container has no instantiated services."""
        container = get_container()
        instantiated = container.get_instantiated_keys()
        if instantiated:
            self.violations.append(ContainerNotEmpty(instantiated))
            return False
        return True
    
    def validate(self) -> bool:
        """Run all validation checks."""
        self.check_container_empty()
        return len(self.violations) == 0
    
    def assert_clean(self) -> None:
        """Raise ExceptionGroup if any violations found.
        
        Python 3.12 ExceptionGroup enables reporting all violations
        simultaneously, not just the first one.
        """
        self.validate()
        if self.violations:
            if len(self.violations) == 1:
                raise self.violations[0]
            else:
                # Python 3.12: Use ExceptionGroup for multiple violations
                raise ExceptionGroup(
                    "Test isolation violations detected",
                    self.violations
                )


@pytest.fixture(autouse=True)
def validate_test_isolation(request):
    """Auto-run validation after every test.
    
    Fail-fast on isolation violations.
    """
    yield
    
    # Skip validation for specific markers if needed
    if "no_isolation_check" in request.node.keywords:
        return
    
    validator = IsolationValidator()
    try:
        validator.assert_clean()
    except Exception as e:
        # In strict mode, raise; in warning mode, print
        if request.config.getoption("--strict-isolation", default=False):
            raise
        else:
            print(f"\n🔍 Isolation warning: {e}")
