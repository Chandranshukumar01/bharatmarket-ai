"""Pytest hooks and CLI options - modular fixture plugin.

Provides pytest collection hooks and CLI options for test execution control.
"""

import pytest
import os


def pytest_addoption(parser):
    """Add custom CLI options for test execution."""
    parser.addoption(
        "--run-e2e",
        action="store_true",
        default=False,
        help="Run End-to-End tests (requires running frontend/backend servers)",
    )
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run slow tests (integration, load, production, degradation)",
    )


def pytest_collection_modifyitems(config, items):
    """
    Skip integration/load/production/degradation/e2e tests by default.
    Run them explicitly with: --run-slow or --run-e2e
    """
    run_slow = config.getoption("--run-slow", default=False)
    run_e2e = (
        config.getoption("--run-e2e", default=False) or os.environ.get("RUN_E2E") == "1"
    )

    skip_slow = pytest.mark.skip(reason="Use --run-slow to run")
    skip_e2e = pytest.mark.skip(reason="Use --run-e2e to run (requires live servers)")

    slow_paths = ("integration", "load", "production", "degradation")
    e2e_paths = ("e2e",)

    for item in items:
        path = str(item.fspath)
        if not run_slow and any(p in path for p in slow_paths):
            item.add_marker(skip_slow)
        if not run_e2e and any(p in path for p in e2e_paths):
            item.add_marker(skip_e2e)


def pytest_ignore_collect(path, config):
    """Bypass files that crash pytest collection due to native DLL init errors."""
    skip_files = [
        "test_embeddings_deep.py",
        "test_competitive_intelligence.py",
        "test_prediction_cache.py",
    ]
    # Also skip duplicate basename files in backend/tests/ that collide with tests/
    backend_tests_dupes = [
        "test_self_healing.py",
    ]
    path_str = str(path)
    for skip in skip_files:
        if skip in path_str:
            return True
    for dupe in backend_tests_dupes:
        if dupe in path_str and "backend" + os.sep + "tests" in path_str:
            return True


def pytest_sessionstart(session):
    """Minimal session start - heavy work deferred to fixtures."""
    pass  # DI registration moved to deferred_di_registration fixture


def pytest_sessionfinish(session, exitstatus):
    """Cleanup after test session."""
    pass
