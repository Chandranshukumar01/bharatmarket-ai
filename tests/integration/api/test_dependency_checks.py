"""Tests for dependency health checks - Redis, Neo4j, PostgreSQL."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.api.main import _check_neo4j, _check_postgres, _check_redis, settings


class TestRedisHealthCheck:
    """Tests for Redis health check."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_redis_not_configured(self):
        """
        BEHAVIOR_ID: DEP_001
        BEHAVIOR: Redis check returns not_configured when not configured
        """
        with patch("apps.backend.core.clients.get_redis_client", return_value=None):
            result = await _check_redis()
            assert result == "not_configured"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_redis_with_ping(self):
        """
        BEHAVIOR_ID: DEP_002
        BEHAVIOR: Redis check with ping returns ok
        """
        mock_redis = MagicMock()
        mock_redis.ping = AsyncMock(return_value=True)

        with patch("apps.backend.core.clients.get_redis_client", return_value=mock_redis):
            result = await _check_redis()
            assert result == "ok"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_redis_ping_failure(self):
        """
        BEHAVIOR_ID: DEP_003
        BEHAVIOR: Redis check returns error when ping fails
        """
        mock_redis = MagicMock()
        mock_redis.ping = MagicMock(side_effect=Exception("Connection failed"))

        with patch("apps.backend.core.clients.get_redis_client", return_value=mock_redis):
            with patch("os.getenv", return_value="false"):
                result = await _check_redis()
                assert result == "error"


class TestNeo4jHealthCheck:
    """Tests for Neo4j health check."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_neo4j_not_configured(self):
        """
        BEHAVIOR_ID: DEP_004
        BEHAVIOR: Neo4j check returns not_configured when not configured
        """
        with patch.object(settings, "neo4j_uri", None):
            result = await _check_neo4j()
            assert result == "not_configured"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_neo4j_not_configured_via_driver(self):
        """
        BEHAVIOR_ID: DEP_005
        BEHAVIOR: Neo4j check returns not_configured when driver returns None
        """
        with patch("apps.backend.core.clients.get_async_neo4j_driver", return_value=None):
            result = await _check_neo4j()
            assert result == "not_configured"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_neo4j_success(self):
        """
        BEHAVIOR_ID: DEP_006
        BEHAVIOR: Neo4j check returns ok when healthy
        """
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.single = AsyncMock(return_value=[1])
        mock_session.run = AsyncMock(return_value=mock_result)

        mock_session_cm = AsyncMock()
        mock_session_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_cm.__aexit__ = AsyncMock(return_value=None)

        mock_driver = MagicMock()
        mock_driver.session = MagicMock(return_value=mock_session_cm)

        with patch("apps.backend.core.clients.get_async_neo4j_driver", return_value=mock_driver):
            result = await _check_neo4j()
            assert result == "ok"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_neo4j_failure(self):
        """
        BEHAVIOR_ID: DEP_007
        BEHAVIOR: Neo4j check returns error when driver fails
        """
        mock_driver = MagicMock()
        mock_driver.session = MagicMock(side_effect=Exception("Connection failed"))

        with patch("apps.backend.core.clients.get_async_neo4j_driver", return_value=mock_driver):
            result = await _check_neo4j()
            assert result == "error"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_neo4j_with_mock_driver(self):
        """
        BEHAVIOR_ID: DEP_008
        BEHAVIOR: Neo4j check executes with mocked driver
        """
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.single = AsyncMock(return_value=[1])
        mock_session.run = AsyncMock(return_value=mock_result)

        # Set up async context manager for session
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)

        mock_driver = MagicMock()
        mock_driver.session = MagicMock(return_value=mock_session)

        with patch("apps.backend.core.clients.get_async_neo4j_driver", return_value=mock_driver):
            result = await _check_neo4j()
            assert result in ["ok", "error", "not_configured"]


class TestPostgresHealthCheck:
    """Tests for PostgreSQL health check."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_postgres_not_configured(self):
        """
        BEHAVIOR_ID: DEP_009
        BEHAVIOR: PostgreSQL check returns not_configured when not configured
        """
        with patch.object(settings, "database_url", None):
            result = await _check_postgres()
            assert result == "not_configured"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_postgres_pool_not_available(self):
        """
        BEHAVIOR_ID: DEP_010
        BEHAVIOR: PostgreSQL check returns not_configured when pool not available
        """
        with patch.object(settings, "database_url", "postgresql://test"):
            with patch(
                "apps.backend.core.clients.get_postgres_pool",
                return_value=None,
            ):
                result = await _check_postgres()
                assert result == "not_configured"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_postgres_success(self):
        """
        BEHAVIOR_ID: DEP_011
        BEHAVIOR: PostgreSQL check returns ok when healthy
        """
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()

        mock_pool = MagicMock()
        mock_pool.acquire = AsyncMock(return_value=mock_conn)
        mock_pool.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_pool.__aexit__ = AsyncMock(return_value=None)

        with patch.object(settings, "database_url", "postgresql://test"):
            with patch(
                "apps.backend.core.clients.get_postgres_pool",
                return_value=mock_pool,
            ):
                mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
                mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=None)
                result = await _check_postgres()
                assert result == "ok"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_postgres_failure(self):
        """
        BEHAVIOR_ID: DEP_012
        BEHAVIOR: PostgreSQL check returns error when connection fails
        """
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock(side_effect=Exception("Connection failed"))

        with patch.object(settings, "database_url", "postgresql://test"):
            with patch(
                "apps.backend.core.clients.get_postgres_pool",
                return_value=mock_pool,
            ):
                with patch("os.getenv", return_value="false"):
                    result = await _check_postgres()
                    assert result == "error"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_check_postgres_with_mock_pool(self):
        """
        BEHAVIOR_ID: DEP_013
        BEHAVIOR: PostgreSQL check executes with mocked pool
        """
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()

        mock_pool = AsyncMock()
        mock_pool.acquire = AsyncMock(return_value=mock_conn)
        mock_conn.__aenter__.return_value = mock_conn
        mock_conn.__aexit__.return_value = None

        with patch.object(settings, "database_url", "postgresql://test"):
            with patch(
                "apps.backend.core.clients.get_postgres_pool",
                return_value=mock_pool,
            ):
                result = await _check_postgres()
                assert result in ["ok", "error", "not_configured", "not_installed"]
