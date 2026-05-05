"""
Security test fixtures - minimal, focused on secret isolation.
"""

import os
from unittest.mock import patch

import pytest


@pytest.fixture
def clean_env():
    """Provide isolated environment for secret testing."""
    with patch.dict(os.environ, {}, clear=True):
        yield


@pytest.fixture
def mock_env_with_secrets():
    """Provide environment with test secrets."""
    test_secrets = {
        "GOOGLE_API_KEY": "sk-google-test123",
        "OPENAI_API_KEY": "sk-openai-test456",
        "CLERK_SECRET_KEY": "sk_clerk_test789",
        "DATABASE_URL": "postgresql://test:test@localhost/test",
    }
    with patch.dict(os.environ, test_secrets, clear=True):
        yield test_secrets
