"""Base test fixture with dependency injection.

NO assertions here. NO test logic. ONLY dependency wiring.
"""

import pytest
from playwright.async_api import Page

from ..pages.auth_page import AuthPage
from ..pages.campaign_page import CampaignPage
from ..pages.dashboard_page import DashboardPage
from ..utils.state_factory import StateFactory


@pytest.fixture
async def auth_page(page: Page):
    """Auth page object - no setup, just wiring."""
    yield AuthPage(page)


@pytest.fixture
async def campaign_page(page: Page):
    """Campaign page object - no setup, just wiring."""
    yield CampaignPage(page)


@pytest.fixture
async def dashboard_page(page: Page):
    """Dashboard page object - no setup, just wiring."""
    yield DashboardPage(page)


@pytest.fixture
async def state_factory():
    """State factory for API-based test data setup.
    
    CRITICAL: This eliminates ALL UI-based setup duplication.
    """
    factory = StateFactory()
    yield factory
    await factory.cleanup()


# Re-export for convenience
pytest_plugins = ["pytest_playwright"]
