"""Dashboard page - actions only, NO assertions.

State transitions: S1 → S2 (dashboard load)
                  S2 → S3 (open form)
                  S5 → S2 (delete returns here)

2026 FIX: Uses sync Playwright API to match pytest-playwright's fixture system.
"""

from playwright.sync_api import Page


class DashboardPage:
    """Dashboard page actions."""

    BASE_URL = "http://localhost:3000"

    def __init__(self, page: Page):
        self.page = page

    def goto(self) -> None:
        """Navigate to dashboard."""
        self.page.goto(f"{self.BASE_URL}/dashboard")
        self.page.wait_for_selector("[data-testid='dashboard']", timeout=5000)

    def click_generate_campaign(self) -> None:
        """Click generate campaign button."""
        self.page.click("button:has-text('Generate'), a:has-text('Generate')")

    def click_analytics(self) -> None:
        """Click analytics tab/link."""
        self.page.click("a:has-text('Analytics'), [data-testid='analytics-tab']")
        self.page.wait_for_selector("[data-testid='analytics']", timeout=5000)

    def get_campaigns_count(self) -> int:
        """Get number of campaigns in list."""
        campaigns = self.page.query_selector_all(
            ".campaign-row, [data-testid='campaign-item']"
        )
        return len(campaigns)

    def is_dashboard_loaded(self) -> bool:
        """Check if dashboard is loaded."""
        return self.page.is_visible("[data-testid='dashboard']")

    def is_analytics_loaded(self) -> bool:
        """Check if analytics section is loaded."""
        return self.page.is_visible("[data-testid='analytics']")

    def get_charts_count(self) -> int:
        """Get number of rendered charts."""
        charts = self.page.query_selector_all(
            ".recharts-wrapper, [data-testid='chart']"
        )
        return len(charts)

    def click_logout(self) -> None:
        """Click logout button."""
        self.page.click("button:has-text('Logout'), [data-testid='logout']")

    def wait_for_offline_indicator(self) -> None:
        """Wait for offline mode indicator."""
        self.page.wait_for_selector(
            ".offline-message, [data-testid='offline'], .offline-indicator",
            timeout=5000,
        )

    def is_offline_indicator_visible(self) -> bool:
        """Check if offline indicator is shown."""
        return self.page.is_visible(".offline-message, [data-testid='offline']")
