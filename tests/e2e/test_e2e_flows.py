"""End-to-end testing utilities for BharatMarket AI."""

import pytest
import pytest_asyncio
import asyncio
from typing import AsyncGenerator
import logging

try:
    from playwright.async_api import async_playwright, Page, Browser
except ImportError:
    Page = type("Page", (), {})
    Browser = type("Browser", (), {})
    async_playwright = None
import logging

logger = logging.getLogger(__name__)


class E2ETestHelper:
    """Helper class for end-to-end tests."""
    
    BASE_URL = "http://localhost:3000"  # Next.js frontend
    API_URL = "http://localhost:8000"     # FastAPI backend
    
    def __init__(self):
        self.browser: Browser = None
        self.page: Page = None
    
    async def setup(self):
        """Setup browser for testing."""
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page()
        
        # Set viewport
        await self.page.set_viewport_size({"width": 1920, "height": 1080})
    
    async def teardown(self):
        """Cleanup after tests."""
        if self.page:
            await self.page.close()
        if self.browser:
            await self.browser.close()
    
    async def login(self, email: str = "test@example.com", password: str = "testpass"):
        """Login to the application."""
        await self.page.goto(f"{self.BASE_URL}/login")
        
        # Fill login form
        await self.page.fill("input[name='email']", email)
        await self.page.fill("input[name='password']", password)
        
        # Submit
        await self.page.click("button[type='submit']")
        
        # Wait for navigation
        await self.page.wait_for_url("**/dashboard")
    
    async def generate_campaign(self, city: str, festival: str, business_type: str, budget: int):
        """Generate a campaign through UI."""
        await self.page.goto(f"{self.BASE_URL}/dashboard/generate")
        
        # Fill form
        await self.page.select_option("select[name='city']", city)
        await self.page.select_option("select[name='festival']", festival)
        await self.page.select_option("select[name='business_type']", business_type)
        await self.page.fill("input[name='budget']", str(budget))
        
        # Submit
        await self.page.click("button[type='submit']")
        
        # Wait for results
        await self.page.wait_for_selector(".campaign-results", timeout=60000)
        
        # Return generated content
        results = await self.page.query_selector_all(".campaign-result")
        return len(results)
    
    async def navigate_to_dashboard(self):
        """Navigate to dashboard."""
        await self.page.goto(f"{self.BASE_URL}/dashboard")
        await self.page.wait_for_selector("[data-testid='dashboard']")
    
    async def check_analytics(self):
        """Check analytics page loads."""
        await self.page.goto(f"{self.BASE_URL}/dashboard/analytics")
        await self.page.wait_for_selector("[data-testid='analytics']")
        
        # Check charts loaded
        charts = await self.page.query_selector_all(".recharts-wrapper")
        return len(charts) > 0


@pytest_asyncio.fixture(autouse=True)
async def e2e_helper():
    """E2E test helper fixture."""
    helper = E2ETestHelper()
    await helper.setup()
    yield helper
    await helper.teardown()


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_user_login(e2e_helper: E2ETestHelper):
    """Test user login flow."""
    await e2e_helper.login()
    
    # Verify on dashboard
    assert "/dashboard" in e2e_helper.page.url


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_campaign_generation(e2e_helper: E2ETestHelper):
    """Test campaign generation end-to-end."""
    await e2e_helper.login()
    
    results_count = await e2e_helper.generate_campaign(
        city="jaipur",
        festival="diwali",
        business_type="retail",
        budget=25000
    )
    
    assert results_count > 0


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_analytics_page_loads(e2e_helper: E2ETestHelper):
    """Test analytics page loads correctly."""
    await e2e_helper.login()
    
    has_charts = await e2e_helper.check_analytics()
    assert has_charts
