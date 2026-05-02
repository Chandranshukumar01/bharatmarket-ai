"""E2E test root configuration.

Uses pytest-playwright's fixture system for proper event loop handling.

CRITICAL: pytest-asyncio's `auto` mode (set in pytest.ini) conflicts with
pytest-playwright because both try to manage the asyncio event loop.
We override asyncio_mode to 'strict' here so pytest-asyncio only claims
tests explicitly marked with @pytest.mark.asyncio, leaving Playwright
tests free to use Playwright's own loop management.
"""

import os
import pytest

# Ensure test mode
os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("E2E_BASE_URL", "http://localhost:3000")
os.environ.setdefault("E2E_API_URL", "http://localhost:8000")

# Page object fixtures - must work with pytest-playwright's page fixture
from tests.e2e.pages.auth_page import AuthPage
from tests.e2e.pages.campaign_page import CampaignPage
from tests.e2e.pages.dashboard_page import DashboardPage
from tests.e2e.utils.state_factory import StateFactory


@pytest.fixture
def auth_page(page):
    """Auth page object - uses pytest-playwright's page fixture."""
    return AuthPage(page)


@pytest.fixture
def campaign_page(page):
    """Campaign page object - uses pytest-playwright's page fixture."""
    return CampaignPage(page)


@pytest.fixture
def dashboard_page(page):
    """Dashboard page object - uses pytest-playwright's page fixture."""
    return DashboardPage(page)


@pytest.fixture
def state_factory():
    """State factory for API-based test data setup.

    Note: This is now a sync fixture that returns the factory.
    Cleanup is handled by the test or a finalizer, not an async yield.
    """
    factory = StateFactory()
    return factory


def pytest_configure(config):
    """Configure E2E test markers and asyncio mode override.

    CRITICAL: Override asyncio_mode to 'strict' for E2E.
    This prevents pytest-asyncio from attempting to manage sync tests
    or fixtures that it shouldn't, avoiding event loop conflicts.
    """
    config.option.asyncio_mode = "strict"

    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "auth: Authentication tests")
    config.addinivalue_line("markers", "campaign: Campaign tests")
    config.addinivalue_line("markers", "validation: Form validation tests")
    config.addinivalue_line("markers", "timeout: Timeout/recovery tests")
    config.addinivalue_line("markers", "network: Network resilience tests")
    config.addinivalue_line("markers", "lifecycle: Campaign lifecycle tests")
    config.addinivalue_line("markers", "resilience: Resilience tests")
    config.addinivalue_line(
        "markers", "degraded: Tests for degraded mode under high load"
    )
