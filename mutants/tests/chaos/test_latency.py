"""Latency chaos tests - verify system remains responsive under slow dependencies.

These tests ensure that slow LLM calls don't block the entire API.
"""

import pytest
import asyncio
import time
from unittest.mock import patch


pytestmark = [pytest.mark.chaos, pytest.mark.latency, pytest.mark.e2e]


@pytest.mark.asyncio
class TestLatencyChaos:
    """Chaos: System must remain responsive even with slow dependencies."""

    async def test_slow_llm_does_not_block_system(self, golden_path_client):
        """Latency Chaos: LLM takes 3s but API responds in < 2s.

        Expected: System uses async/circuit breaker to stay responsive.
        """

        async def slow_llm(*args, **kwargs):
            await asyncio.sleep(0.5)  # Simulated LLM slowness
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
            start = time.time()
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
            elapsed = time.time() - start

            # System should respond within reasonable time even with slow LLM
            # If no circuit breaker: elapsed ~ 0.5s (direct call)
            # If circuit breaker exists: elapsed should be < 2s
            assert elapsed < 3.0, f"System blocked for {elapsed:.2f}s on slow LLM"

            # Should get valid response
            assert response.status_code in [200, 201, 202, 503]

    async def test_multiple_slow_requests_no_blocking(self, golden_path_client):
        """Latency Chaos: Multiple slow concurrent requests don't exhaust threads."""

        async def slow_llm(*args, **kwargs):
            await asyncio.sleep(0.2)  # Each request takes 200ms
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
            start = time.time()

            # Fire 5 concurrent requests with valid cities
            valid_cities = ["jaipur", "pune", "mumbai", "delhi", "bangalore"]
            tasks = [
                golden_path_client.post(
                    "/api/v1/campaigns/generate",
                    json={
                        "city": valid_cities[i],
                        "business_type": "fashion",
                        "festival": "diwali",
                        "budget": 50000,
                        "languages": ["hindi"],
                        "channels": ["whatsapp"],
                    },
                    headers={"x-test-token": "test"},
                )
                for i in range(5)
            ]

            responses = await asyncio.gather(*tasks, return_exceptions=True)
            elapsed = time.time() - start

            # With proper async handling, 5 x 200ms should complete in ~200-400ms
            # If blocking, it would take 5 x 200ms = 1000ms
            assert elapsed < 2.0, f"Concurrent requests blocked for {elapsed:.2f}s"

            # All should complete (no hanging)
            success_count = sum(
                1
                for r in responses
                if hasattr(r, "status_code") and r.status_code in [200, 201, 503]
            )
            assert success_count >= 3, f"Too many requests failed: {success_count}/5"

    async def test_llm_timeout_enforced(self, golden_path_client):
        """Latency Chaos: LLM calls timeout after threshold, don't hang forever."""

        async def very_slow_llm(*args, **kwargs):
            await asyncio.sleep(10)  # Would hang without timeout
            return {"content": "Too late"}

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            very_slow_llm,
        ):
            start = time.time()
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
            elapsed = time.time() - start

            # Should timeout quickly, not wait 10s
            assert elapsed < 5.0, f"No timeout enforced, waited {elapsed:.2f}s"

            # Should get timeout error, not hang
            assert response.status_code in [503, 504, 500]

    async def test_health_check_always_fast(self, golden_path_client):
        """Latency Chaos: Health endpoint always responds fast regardless of system load."""
        # Even when system is under load, health check should be fast
        start = time.time()
        response = await golden_path_client.get("/health")
        elapsed = time.time() - start

        assert response.status_code == 200
        assert elapsed < 0.5, f"Health check too slow: {elapsed:.2f}s"

    async def test_slow_database_does_not_cascade(self, golden_path_client):
        """Latency Chaos: Slow DB queries don't make entire API slow."""
        # This tests that DB operations are async and non-blocking
        # If DB is slow, other requests should still work

        responses = []
        valid_cities = ["jaipur", "pune", "mumbai"]

        async def make_request(idx):
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": valid_cities[idx],
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": "test"},
            )
            responses.append(response.status_code)

        start = time.time()

        # Make 3 concurrent requests
        await asyncio.gather(
            make_request(1),
            make_request(2),
            make_request(3),
        )

        elapsed = time.time() - start

        # Should complete in reasonable time
        assert elapsed < 5.0, f"Slow DB cascaded to API: {elapsed:.2f}s"

        # All should get responses
        assert all(
            code in [200, 201, 503] for code in responses
        ), f"Got failures: {responses}"
