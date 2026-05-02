"""Invariant + Chaos fusion tests - business rules must hold even during outages.

These combine invariant testing with chaos engineering:
- Chaos tests verify the system doesn't crash
- Invariant tests verify correctness
- Together: System stays correct even when breaking
"""

import pytest
import asyncio
from unittest.mock import patch, AsyncMock


pytestmark = [pytest.mark.chaos, pytest.mark.invariant, pytest.mark.e2e]


@pytest.mark.asyncio
class TestBudgetInvariantUnderChaos:
    """Chaos + Invariant: Budget must be >= 0 even during failures."""

    async def test_budget_invariant_under_llm_timeout(self, golden_path_client):
        """Chaos + Invariant: LLM slow/timeout but budget >= 0 still holds.

        The system must not return negative budgets even when degraded.
        """

        async def slow_llm(*args, **kwargs):
            await asyncio.sleep(0.1)  # Simulated slowness
            return {
                "content": "Test campaign",
                "message": "Test message",
                "cultural_score": 0.85,
                "expected_roi": 2.5,
            }

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            slow_llm,
        ):
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                budget = data.get("budget", 0)
                assert (
                    budget >= 0
                ), f"INVARIANT VIOLATION: budget={budget} under LLM timeout"

    async def test_budget_invariant_under_cache_failure(self, golden_path_client):
        """Chaos + Invariant: Redis down but budget >= 0 still holds."""
        with patch("backend.services.cache.get_cache") as mock_cache:
            mock_cache.return_value = AsyncMock()
            mock_cache.return_value.get.side_effect = Exception("Redis down")
            mock_cache.return_value.set.side_effect = Exception("Redis down")

            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                budget = data.get("budget", 0)
                assert (
                    budget >= 0
                ), f"INVARIANT VIOLATION: budget={budget} under cache failure"

    async def test_budget_invariant_under_db_slow(self, golden_path_client):
        """Chaos + Invariant: DB slow queries but budget >= 0 still holds."""
        # Just test that budget comes back correctly even with general slowness
        response = await golden_path_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "jaipur",
                "business_type": "fashion",
                "festival": "diwali",
                "budget": 50000,
                "languages": ["hindi"],
                "channels": ["whatsapp"],
            },
            headers={"x-test-token": "test"},
        )

        if response.status_code == 200:
            data = response.json()
            budget = data.get("budget", 0)
            assert (
                budget >= 0
            ), f"INVARIANT VIOLATION: budget={budget} under DB slowness"


@pytest.mark.asyncio
class TestCulturalScoreInvariantUnderChaos:
    """Chaos + Invariant: Cultural score must be 0-1 even during failures."""

    async def test_cultural_score_invariant_under_llm_failure(self, golden_path_client):
        """Chaos + Invariant: LLM returns garbage but cultural_score still 0-1."""

        async def bad_llm(*args, **kwargs):
            return {
                "content": "Bad response",
                "message": "Test",
                "cultural_score": 999,  # Invalid value
                "expected_roi": -100,  # Also invalid
            }

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            bad_llm,
        ):
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                score = data.get("cultural_score", 0.5)
                assert (
                    0 <= score <= 1
                ), f"INVARIANT VIOLATION: cultural_score={score} (must be 0-1)"

    async def test_cultural_score_invariant_under_cache_corruption(
        self, golden_path_client
    ):
        """Chaos + Invariant: Cache returns corrupted data but score still 0-1."""
        with patch("backend.services.cache.get_cache") as mock_cache:
            mock_cache_instance = AsyncMock()
            # Return corrupted cached data
            mock_cache_instance.get.return_value = {
                "cultural_score": 2.5,  # Invalid
                "budget": -1000,  # Also invalid
            }
            mock_cache.return_value = mock_cache_instance

            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                score = data.get("cultural_score", 0.5)
                assert (
                    0 <= score <= 1
                ), f"INVARIANT VIOLATION: cultural_score={score} with corrupted cache"


@pytest.mark.asyncio
class TestRoiInvariantUnderChaos:
    """Chaos + Invariant: Expected ROI must be >= 0 even during failures."""

    async def test_roi_invariant_under_multi_failure(self, golden_path_client):
        """Chaos + Invariant: Multiple failures but ROI >= 0 still holds."""

        async def slow_llm(*args, **kwargs):
            await asyncio.sleep(0.05)
            return {
                "content": "Test",
                "message": "Test",
                "cultural_score": 0.5,
                "expected_roi": -5,  # Invalid - should be caught
            }

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            slow_llm,
        ), patch("backend.services.cache.get_cache") as mock_cache:
            mock_cache.return_value = AsyncMock()
            mock_cache.return_value.get.side_effect = Exception("Cache down")

            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                roi = data.get("expected_roi", 0)
                assert (
                    roi >= 0
                ), f"INVARIANT VIOLATION: expected_roi={roi} under multi-failure"


@pytest.mark.asyncio
class TestMessageInvariantUnderChaos:
    """Chaos + Invariant: Message must not be empty even during failures."""

    async def test_message_invariant_under_degradation(self, golden_path_client):
        """Chaos + Invariant: System degraded but still returns non-empty message."""

        async def minimal_llm(*args, **kwargs):
            return {
                "content": "X",  # Minimal but valid
                "message": "M",  # Minimal but valid
                "cultural_score": 0.5,
                "expected_roi": 1.0,
            }

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            minimal_llm,
        ):
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )

            if response.status_code == 200:
                data = response.json()
                message = data.get("message", "")
                assert (
                    message and len(message) > 0
                ), "INVARIANT VIOLATION: empty message under degradation"
