"""Auth page - actions only, NO assertions.

State transitions: S0 → S1 (success), S0 → S9 (failure)

2026 FIX: Uses sync Playwright API to match pytest-playwright's fixture system.
"""

from playwright.sync_api import Page


class AuthPage:
    """Authentication page actions."""

    BASE_URL = "http://localhost:3000"

    def __init__(self, page: Page):
        self.page = page

    def goto_login(self) -> None:
        """Navigate to login page."""
        self.page.goto(f"{self.BASE_URL}/login")
        self.page.wait_for_selector("input[name='email']", timeout=5000)

    def goto_signup(self) -> None:
        """Navigate to signup page."""
        self.page.goto(f"{self.BASE_URL}/signup")
        self.page.wait_for_selector("input[name='email']", timeout=5000)

    def fill_credentials(self, email: str, password: str) -> None:
        """Fill login/signup form."""
        self.page.fill("input[name='email']", email)
        self.page.fill("input[name='password']", password)

    def submit_form(self) -> None:
        """Submit auth form."""
        self.page.click("button[type='submit']")

    def login(self, email: str, password: str) -> None:
        """Complete login flow."""
        self.goto_login()
        self.fill_credentials(email, password)
        self.submit_form()

    def signup(self, email: str, password: str) -> None:
        """Complete signup flow."""
        self.goto_signup()
        self.fill_credentials(email, password)
        self.submit_form()

    def get_error_message(self) -> str:
        """Get error message text."""
        error_el = self.page.query_selector(".error-message")
        if error_el:
            return error_el.text_content() or ""
        return ""

    def is_error_visible(self) -> bool:
        """Check if error is displayed."""
        return self.page.is_visible(".error-message")

    def wait_for_dashboard(self, timeout: int = 10000) -> None:
        """Wait for dashboard navigation."""
        self.page.wait_for_url("**/dashboard", timeout=timeout)
