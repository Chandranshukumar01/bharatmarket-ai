"""Campaign page - actions only, NO assertions.

State transitions: S2 → S3 → S4 → S5 (success)
                  S3 → S7 (validation error)
                  S4 → S8 (timeout)
                  S5 → S6 → S5 (edit)
                  S5 → S2 (delete)

2026 FIX: Uses sync Playwright API to match pytest-playwright's fixture system.
"""

from playwright.sync_api import Page
from typing import Optional


class CampaignPage:
    """Campaign management page actions."""

    BASE_URL = "http://localhost:3000"

    def __init__(self, page: Page):
        self.page = page

    def goto_generate(self) -> None:
        """Navigate to campaign generation form."""
        self.page.goto(f"{self.BASE_URL}/dashboard/generate")
        self.page.wait_for_selector("select[name='city']", timeout=5000)

    def fill_form(
        self,
        city: str,
        festival: str,
        business_type: str,
        budget: int,
        language: str = "hindi",
        channel: str = "whatsapp"
    ) -> None:
        """Fill campaign generation form."""
        self.page.select_option("select[name='city']", city)
        self.page.select_option("select[name='festival']", festival)
        self.page.select_option("select[name='business_type']", business_type)
        self.page.fill("input[name='budget']", str(budget))

        # Optional fields
        if language:
            try:
                self.page.select_option("select[name='language']", language)
            except Exception:
                pass  # Language selector might not exist

        if channel:
            try:
                self.page.check(f"input[value='{channel}']")
            except Exception:
                pass

    def submit_form(self) -> None:
        """Submit campaign form."""
        self.page.click("button[type='submit']")

    def create_campaign(
        self,
        city: str,
        festival: str,
        business_type: str,
        budget: int
    ) -> None:
        """Complete campaign creation flow."""
        self.goto_generate()
        self.fill_form(city, festival, business_type, budget)
        self.submit_form()

    def wait_for_results(self, timeout: int = 60000) -> None:
        """Wait for campaign generation results."""
        self.page.wait_for_selector(
            ".campaign-results, .error-message, .timeout-message",
            timeout=timeout
        )

    def get_results_count(self) -> int:
        """Get number of campaign results."""
        results = self.page.query_selector_all(".campaign-result")
        return len(results)

    def is_results_visible(self) -> bool:
        """Check if results are displayed."""
        return self.page.is_visible(".campaign-results")

    def is_error_visible(self) -> bool:
        """Check if error is displayed."""
        return self.page.is_visible(".error-message")

    def is_timeout_visible(self) -> bool:
        """Check if timeout message is displayed."""
        return self.page.is_visible(".timeout-message")

    def get_error_message(self) -> str:
        """Get error message text."""
        error_el = self.page.query_selector(".error-message")
        if error_el:
            return error_el.text_content() or ""
        return ""

    def click_retry(self) -> None:
        """Click retry button."""
        self.page.click("button:has-text('Retry'), button:has-text('Try Again')")

    def click_edit(self) -> None:
        """Click edit button on campaign."""
        self.page.click("button:has-text('Edit'), [data-testid='edit-campaign']")
        self.page.wait_for_selector("[data-testid='edit-form']", timeout=5000)

    def save_edit(self) -> None:
        """Save campaign edits."""
        self.page.click("button:has-text('Save')")

    def click_delete(self) -> None:
        """Click delete button on campaign."""
        self.page.click("button:has-text('Delete'), [data-testid='delete-campaign']")

    def confirm_delete(self) -> None:
        """Confirm deletion in modal."""
        self.page.click("button:has-text('Confirm'), button:has-text('Yes')")

    def edit_budget(self, new_budget: int) -> None:
        """Edit campaign budget."""
        self.page.fill("input[name='budget']", str(new_budget))
