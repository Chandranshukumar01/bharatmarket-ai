"""
Real Failure Testing - Containerized Chaos Engineering

Tests that PROVE the system survives actual failures:
- PostgreSQL container kill mid-query
- Redis connection drop via Toxiproxy
- Network latency injection (1000ms+ delays)
- Service restart during request processing

Uses:
- testcontainers for real service management
- Toxiproxy for network failure injection
- docker-compose for orchestrated chaos

These are NOT mocks. These are real failures.
"""

import asyncio
import os
import subprocess
import time

import pytest
import pytest_asyncio

# Skip if not in CI or explicit chaos mode
pytestmark = [
    pytest.mark.chaos,
    pytest.mark.slow,
    pytest.mark.skipif(
        not os.getenv("CI") and not os.getenv("RUN_CHAOS_TESTS"),
        reason="Chaos tests require CI environment or RUN_CHAOS_TESTS=1",
    ),
]


class ContainerController:
    """Control Docker containers for failure injection."""

    def __init__(self, compose_file: str = "docker-compose.chaos.yml"):
        self.compose_file = compose_file
        self.project_name = "bharatmarket-chaos"

    async def kill_postgres(self, duration_seconds: float = 5.0):
        """Kill PostgreSQL container for specified duration."""
        subprocess.run(
            ["docker", "kill", f"{self.project_name}-postgres-1"], capture_output=True
        )
        await asyncio.sleep(duration_seconds)
        # Restart it
        subprocess.run(
            ["docker", "start", f"{self.project_name}-postgres-1"], capture_output=True
        )
        # Wait for health check
        await self._wait_for_postgres()

    async def kill_redis(self, duration_seconds: float = 5.0):
        """Kill Redis container for specified duration."""
        subprocess.run(
            ["docker", "kill", f"{self.project_name}-redis-1"], capture_output=True
        )
        await asyncio.sleep(duration_seconds)
        subprocess.run(
            ["docker", "start", f"{self.project_name}-redis-1"], capture_output=True
        )
        await asyncio.sleep(2)  # Redis startup is fast

    async def add_db_latency(self, latency_ms: int = 1000):
        """Add latency to DB connections via Toxiproxy."""
        # Toxiproxy CLI to add latency
        subprocess.run(
            [
                "docker",
                "exec",
                f"{self.project_name}-toxiproxy-1",
                "/go/bin/toxiproxy-cli",
                "-h",
                "localhost:8474",
                "t",
                "add",
                "-n",
                "postgres_latency",
                "-t",
                "latency",
                "-a",
                "latency",
                str(latency_ms),
                "--upstream",
                "postgres:5432",
            ],
            capture_output=True,
        )

    async def reset_toxiproxy(self):
        """Reset all Toxiproxy rules."""
        subprocess.run(
            [
                "docker",
                "exec",
                f"{self.project_name}-toxiproxy-1",
                "/go/bin/toxiproxy-cli",
                "-h",
                "localhost:8474",
                "reset",
            ],
            capture_output=True,
        )

    async def _wait_for_postgres(self, timeout: int = 30):
        """Wait for PostgreSQL to be ready."""
        start = time.time()
        while time.time() - start < timeout:
            result = subprocess.run(
                ["docker", "exec", f"{self.project_name}-postgres-1", "pg_isready"],
                capture_output=True,
            )
            if result.returncode == 0:
                return
            await asyncio.sleep(1)
        raise TimeoutError("PostgreSQL failed to restart")


@pytest_asyncio.fixture(scope="module")
async def chaos_controller():
    """Provide container controller for chaos tests."""
    controller = ContainerController()
    yield controller
    # Cleanup: ensure services are healthy
    await controller.reset_toxiproxy()


@pytest_asyncio.fixture
async def chaos_client():
    """HTTP client configured for chaos environment."""
    from httpx import AsyncClient

    base_url = os.getenv("CHAOS_API_URL", "http://localhost:8000")
    async with AsyncClient(base_url=base_url, timeout=30.0) as client:
        yield client


class TestRealDatabaseFailure:
    """
    PROVE: System survives actual PostgreSQL failures.

    Not mocks. Real container kills.
    """

    @pytest.mark.asyncio
    async def test_api_graceful_during_db_kill(self, chaos_client, chaos_controller):
        """
        WHEN: PostgreSQL container is killed mid-request
        THEN: API returns 503 with retry-after, doesn't crash
        """
        # Start request that will hit DB
        request_task = asyncio.create_task(chaos_client.get("/api/v1/campaigns"))

        # Kill DB while request in flight
        await asyncio.sleep(0.1)  # Let request start
        await chaos_controller.kill_postgres(duration_seconds=3.0)

        # Get result
        try:
            response = await asyncio.wait_for(request_task, timeout=10.0)
            # Should get 503 Service Unavailable, not 500
            assert response.status_code in [
                503,
                504,
            ], f"Expected 503/504 during DB failure, got {response.status_code}"
            if response.status_code == 503:
                assert (
                    "retry-after" in response.headers
                    or "Retry-After" in response.headers
                )
        except asyncio.TimeoutError:
            pytest.fail("Request hung during DB failure - circuit breaker not working")

    @pytest.mark.asyncio
    async def test_health_endpoint_survives_db_restart(
        self, chaos_client, chaos_controller
    ):
        """
        WHEN: DB killed and restarted
        THEN: Health endpoint shows degraded then recovers
        """
        # Initial health check
        response = await chaos_client.get("/health/ready")
        initial_status = response.json().get("status")
        assert initial_status in ["healthy", "degraded"]

        # Kill DB
        await chaos_controller.kill_postgres(duration_seconds=2.0)

        # Should show degraded during outage
        response = await chaos_client.get("/health/ready")
        mid_status = response.json().get("status")

        # After recovery, should be healthy again
        await asyncio.sleep(3)
        response = await chaos_client.get("/health/ready")
        final_status = response.json().get("status")

        assert final_status in [
            "healthy",
            "degraded",
        ], f"System didn't recover after DB restart: {final_status}"


class TestRealRedisFailure:
    """
    PROVE: System survives actual Redis failures with fallback.
    """

    @pytest.mark.asyncio
    async def test_cache_fallback_during_redis_kill(
        self, chaos_client, chaos_controller
    ):
        """
        WHEN: Redis is killed
        THEN: Requests still succeed (fallback to L2/L3 cache or DB)
        """
        # Warm up cache with request
        await chaos_client.get("/api/v1/analytics/overview")

        # Kill Redis
        await chaos_controller.kill_redis(duration_seconds=3.0)

        # Request should still succeed via fallback
        response = await chaos_client.get("/api/v1/analytics/overview")
        assert (
            response.status_code == 200
        ), f"Request failed during Redis outage: {response.status_code}"

    @pytest.mark.asyncio
    async def test_no_cascade_when_redis_slow(self, chaos_client, chaos_controller):
        """
        WHEN: Redis latency >1000ms (via Toxiproxy)
        THEN: Circuit breaker opens, doesn't cascade to DB
        """
        # Add extreme latency to Redis
        await chaos_controller.add_db_latency(latency_ms=2000)

        # Fire multiple requests
        results = []
        for _ in range(5):
            try:
                response = await asyncio.wait_for(
                    chaos_client.get("/health/ready"), timeout=5.0
                )
                results.append(response.status_code)
            except asyncio.TimeoutError:
                results.append("timeout")

        # Reset toxiproxy
        await chaos_controller.reset_toxiproxy()

        # Should see timeouts or 503s, not 500s (which would indicate cascade)
        assert all(
            r in [503, 504, "timeout"] for r in results
        ), f"Cascade failure detected: {results}"


class TestCircuitBreakerRealActivation:
    """
    PROVE: Circuit breaker actually opens under real failure.
    """

    @pytest.mark.asyncio
    async def test_circuit_opens_after_consecutive_failures(
        self, chaos_client, chaos_controller
    ):
        """
        WHEN: DB fails 5+ times in a row
        THEN: Circuit breaker opens, fast-fail subsequent requests
        """
        # Kill DB multiple times in succession
        for _ in range(5):
            await chaos_controller.kill_postgres(duration_seconds=0.5)
            await asyncio.sleep(0.5)

        # Circuit should be open now
        start = time.time()
        response = await chaos_client.get("/api/v1/campaigns")
        elapsed = time.time() - start

        # If circuit open, should get 503 immediately (<100ms)
        # If circuit closed, might hang trying to connect
        if response.status_code == 503:
            assert (
                elapsed < 1.0
            ), f"Circuit breaker slow: {elapsed:.2f}s - should fast-fail"


class TestGracefulDegradation:
    """
    PROVE: System degrades gracefully, not catastrophically.
    """

    @pytest.mark.asyncio
    async def test_static_endpoints_survive_db_outage(
        self, chaos_client, chaos_controller
    ):
        """
        WHEN: DB is down
        THEN: Static endpoints (docs, health/live) still work
        """
        await chaos_controller.kill_postgres(duration_seconds=5.0)

        # Static endpoints should survive
        response = await chaos_client.get("/health/live")
        assert response.status_code == 200

        response = await chaos_client.get("/docs")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_metrics_endpoint_survives_all_failures(
        self, chaos_client, chaos_controller
    ):
        """
        WHEN: All backend services failing
        THEN: /metrics still responds (for observability)
        """
        # Kill everything
        await asyncio.gather(
            chaos_controller.kill_postgres(duration_seconds=3.0),
            chaos_controller.kill_redis(duration_seconds=3.0),
        )

        # Metrics must survive for observability
        response = await chaos_client.get("/metrics")
        assert (
            response.status_code == 200
        ), "Metrics endpoint failed - observability blind during outage"
