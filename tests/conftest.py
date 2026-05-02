"""Minimal test configuration - imports modular fixtures.

This is the orchestration layer. Heavy logic lives in fixture modules.
"""

import os
import sys
from unittest.mock import MagicMock

# CRITICAL: Set environment BEFORE any backend imports
os.environ.setdefault("TEST_MODE", "true")
os.environ["OTEL_SDK_DISABLED"] = "true"

# CRITICAL: Mock modules that cause import side effects
sys.modules["langgraph_checkpoint_postgres"] = MagicMock()
sys.modules["langgraph.checkpoint.postgres"] = MagicMock()

# Register modular fixtures via pytest plugin system
pytest_plugins = [
    "tests.fixtures.pytest_hooks",
    "tests.fixtures.environment",
    "tests.fixtures.database",
    "tests.fixtures.factories",
    "tests.fixtures.mocks",
    "tests.fixtures.di_container",
    "tests.fixtures.http_client",
    "tests.fixtures.memory_store",
]

# Core test configuration (minimal)
import secrets

# Generate secure test token for authentication bypass
TEST_AUTH_TOKEN = os.environ.get("TEST_AUTH_TOKEN", "")
if not TEST_AUTH_TOKEN or len(TEST_AUTH_TOKEN) < 32:
    TEST_AUTH_TOKEN = secrets.token_urlsafe(32)
    os.environ["TEST_AUTH_TOKEN"] = TEST_AUTH_TOKEN

# Set dummy API keys for tests
os.environ.setdefault("GOOGLE_API_KEY", "test-google-key-123")
os.environ.setdefault("TIMEGPT_API_KEY", "test-timegpt-key-123")
os.environ.setdefault("OPENAI_API_KEY", "test-openai-key-123")
os.environ.setdefault("CLERK_SECRET_KEY", "test-clerk-key-123")
os.environ.setdefault("CLERK_PUBLISHABLE_KEY", "pk_test_123")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-123")
os.environ.setdefault("API_KEY", "test-api-key-123")
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/test.db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")
