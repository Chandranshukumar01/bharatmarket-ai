"""Shared fixtures for domain unit tests.

These fixtures are shared across domain tests for consistency.
"""

import pytest


@pytest.fixture
def test_city_mumbai():
    """Test city fixture for Mumbai."""
    return "mumbai"
