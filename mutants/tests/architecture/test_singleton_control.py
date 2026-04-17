"""Singleton Control Test

2026 Industrial Standard: Architecture guardrail test to prevent lifecycle boundary
failures caused by @lru_cache on stateful services.

@lru_cache causes:
- Cross-request data bleed
- Test order dependency
- Impossible hot-reload correctness

This test enforces ServiceContainer adoption for proper lifecycle management.
"""

from pathlib import Path
import pytest


def test_no_lru_cache_on_services():
    """Lifecycle Boundary: @lru_cache causes state leaks between tests/requests.

    2026 Standard: Use ServiceContainer for explicit lifecycle management.

    Allowed exceptions (whitelist):
    - clients.py: Connection factories (stateless)
    - config_loader.py: Static config (immutable)
    - settings.py: Pydantic settings (already singleton)
    - Pure utility functions with no side effects

    See: backend/di/container.py for ServiceContainer implementation
    """
    services_dir = Path("backend/services")
    violations = []

    # Whitelist: Files allowed to use @lru_cache (stateless utilities only)
    whitelist = {
        "clients.py",  # Connection factories - already using proper lifecycle
        "config_loader.py",  # Static config loading
        "settings.py",  # Pydantic settings with built-in caching
        "__init__.py",
    }

    for py_file in services_dir.rglob("*.py"):
        if py_file.name in whitelist or py_file.name.startswith("test_"):
            continue

        content = py_file.read_text(encoding="utf-8")

        # Check for @lru_cache decorator (skip comments)
        lines = content.split("\n")
        for i, line in enumerate(lines):
            # Skip comment lines
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if "@lru_cache" in line:
                # Get next non-empty line
                for j in range(i + 1, min(i + 5, len(lines))):
                    next_line = lines[j].strip()
                    if next_line and not next_line.startswith("#"):
                        # If next line is 'class', it's definitely a violation
                        if next_line.startswith("class "):
                            violations.append(
                                f"{py_file}:{j+1} (class with @lru_cache)"
                            )
                        # If next line is 'def', check if it has side effects
                        elif next_line.startswith("def "):
                            # For now, flag all - can whitelist specific functions later
                            violations.append(
                                f"{py_file}:{j+1} (function with @lru_cache)"
                            )
                        break

    # Allow specific files with proper justification
    allowed_with_justification = {
        "vector_store/factory.py": "Factory pattern with stateless client creation",
        "clients.py": "Connection factories with proper cleanup in lifespan",
    }

    # Filter out allowed violations
    filtered_violations = [
        v
        for v in violations
        if not any(allowed in v for allowed in allowed_with_justification.keys())
    ]

    assert not filtered_violations, (
        "@lru_cache violations (lifecycle boundary failure):\n"
        + "\n".join(filtered_violations)
        + "\n\n2026 Migration Path:"
        + "\n1. Register service in ServiceContainer (backend/di/container.py)"
        + "\n2. Use container.get('service_name') instead of @lru_cache function"
        + "\n3. For tests: container.reset() provides isolation"
    )


def test_global_state_pattern_audit():
    """Audit global variable usage in services.

    Global variables cause:
    - Hidden dependencies
    - Test isolation failures
    - Thread safety issues

    2026 Standard: All state lives in ServiceContainer with explicit scope.
    """
    services_dir = Path("backend/services")
    violations = []

    # Patterns that indicate global state
    global_patterns = [
        "_instance = None",  # Singleton pattern
        "_cache = {}",  # Module-level cache
        "_state = ",  # Module-level state
    ]

    for py_file in services_dir.rglob("*.py"):
        if py_file.name.startswith("__") or py_file.name.startswith("test_"):
            continue

        content = py_file.read_text(encoding="utf-8")

        for pattern in global_patterns:
            if pattern in content:
                violations.append(f"{py_file}: {pattern}")

    # For now, this is informational - we have 120+ instances to fix
    # In Phase 2, this becomes a hard requirement
    if violations:
        pytest.xfail(
            f"Found {len(violations)} global state patterns to migrate in Phase 2:\n"
            + "\n".join(violations[:10])  # Show first 10
            + "\n\nFull list in migration tracking. Use ServiceContainer for Phase 2 fix."
        )
