"""Basic integration smoke test — with Redis detect-and-mock strategy."""
import pytest
import asyncio
from sqlalchemy import text
import os


@pytest.mark.integration
class TestInfrastructureConnectivity:

    async def test_postgres_connection(self):
        """PostgreSQL should be reachable and respond to queries."""
        from backend.core.clients import get_postgres_pool
        pool_res = get_postgres_pool()
        pool = await pool_res if asyncio.iscoroutine(pool_res) else pool_res
        assert pool is not None, "PostgreSQL pool not available"
        
        acq_res = pool.acquire()
        async with (await acq_res if asyncio.iscoroutine(acq_res) else acq_res) as conn:
            result = await conn.execute(text("SELECT 1"))
            assert result is not None

    async def test_redis_connection(self, redis_client):
        """Redis should be reachable and respond to ping."""
        # The redis_client fixture handles detect-and-mock
        assert redis_client is not None
        result = await redis_client.ping()
        assert result is True

    async def test_api_health_endpoint(self, async_client):
        """API /health/ready endpoint should return 200."""
        # Requires DATABASE_URL to be set to the postgres_container URL
        # and main.py to be TEST_MODE aware.
        response = await async_client.get("/health/ready")
        
        # Diagnostic print if fails
        if response.status_code != 200:
            print(f"Health check failed with {response.status_code}: {response.text}")
            
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("healthy", "degraded")
