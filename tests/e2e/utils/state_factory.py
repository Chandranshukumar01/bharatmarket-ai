"""State Factory - API-based test setup (ZERO UI DUPLICATION).

CRITICAL: This is what makes the test suite industrial-grade.
- Tests UI login ONCE (T1 validation)
- All other tests use API to create authenticated state
- 10x faster, zero flakiness from UI setup

2026 FIX: Uses sync httpx.Client to match pytest-playwright's sync fixture system.

Usage:
    # Instead of UI signup (slow, flaky):
    auth_page.signup("user@test.com", "pass")

    # Use API (fast, reliable):
    user = state_factory.create_user()
    page.goto(f"/dashboard?token={user.token}")
"""

import httpx
from dataclasses import dataclass
from typing import Optional, List
import os


@dataclass
class TestUser:
    """Authenticated test user."""
    id: str
    email: str
    token: str
    password: str = "testpass123"


@dataclass
class TestCampaign:
    """Test campaign created via API."""
    id: str
    city: str
    festival: str
    business_type: str
    budget: int
    user_id: str


class StateFactory:
    """Factory for creating test state via API calls.

    This eliminates ALL setup duplication:
    - No repeated UI logins
    - No repeated form submissions
    - Direct database/API integration
    """

    def __init__(self):
        self.base_url = os.getenv("E2E_API_URL", "http://localhost:8000")
        self.frontend_url = os.getenv("E2E_BASE_URL", "http://localhost:3000")
        self._cleanup_users: List[str] = []
        self._cleanup_campaigns: List[str] = []
        self._client: Optional[httpx.Client] = None

    def _get_client(self) -> httpx.Client:
        """Get or create HTTP client."""
        if self._client is None:
            token = os.getenv("TEST_AUTH_TOKEN", "12345678901234567890123456789012")
            self._client = httpx.Client(
                base_url=self.base_url,
                headers={
                    "x-test-token": token,
                    "Authorization": f"Bearer {token}"
                }
            )
        return self._client

    def create_user(
        self,
        email: Optional[str] = None,
        password: str = "testpass123"
    ) -> TestUser:
        """Create authenticated user via API.

        Returns user with valid session token.

        CRITICAL: This replaces UI signup in all tests except T1.
        """
        client = self._get_client()

        if email is None:
            import uuid
            email = f"test_{uuid.uuid4().hex[:8]}@example.com"

        # Create user via API
        response = client.post(
            "/api/v1/auth/test-create-user",
            json={"email": email, "password": password}
        )

        if response.status_code not in (200, 201):
            # Fallback: create via regular signup endpoint
            response = client.post(
                "/api/v1/auth/signup",
                json={"email": email, "password": password}
            )

        response.raise_for_status()
        data = response.json()

        user = TestUser(
            id=data.get("id", data.get("user_id", "")),
            email=email,
            token=data.get("token", data.get("access_token", "")),
            password=password
        )

        self._cleanup_users.append(user.id)
        return user

    def create_campaign(
        self,
        user: TestUser,
        city: str = "jaipur",
        festival: str = "diwali",
        business_type: str = "jewelry",
        budget: int = 50000
    ) -> TestCampaign:
        """Create campaign via API.

        CRITICAL: This replaces UI campaign creation in all tests except T6/T7.
        """
        client = self._get_client()

        response = client.post(
            "/api/v1/campaigns/generate",
            headers={"Authorization": f"Bearer {user.token}"},
            json={
                "city": city,
                "festival": festival,
                "business_type": business_type,
                "budget": budget,
                "languages": ["hindi"],
                "channels": ["whatsapp"],
                "tone": "traditional"
            }
        )

        response.raise_for_status()
        data = response.json()

        campaign = TestCampaign(
            id=data.get("campaign_id", data.get("id", "")),
            city=city,
            festival=festival,
            business_type=business_type,
            budget=budget,
            user_id=user.id
        )

        self._cleanup_campaigns.append(campaign.id)
        return campaign

    def get_authenticated_url(self, user: TestUser, path: str = "/dashboard") -> str:
        """Get URL with auth token for direct navigation.

        Usage:
            page.goto(state_factory.get_authenticated_url(user, "/dashboard"))
        """
        return f"{self.frontend_url}{path}?auth_token={user.token}"

    def cleanup(self) -> None:
        """Clean up created test data.

        Runs automatically via fixture teardown.
        """
        if not self._client:
            return

        # Delete campaigns first (foreign key constraints)
        for campaign_id in self._cleanup_campaigns:
            try:
                self._client.delete(f"/api/v1/test/campaigns/{campaign_id}")
            except Exception:
                pass  # Ignore cleanup errors

        # Delete users
        for user_id in self._cleanup_users:
            try:
                self._client.delete(f"/api/v1/test/users/{user_id}")
            except Exception:
                pass

        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
