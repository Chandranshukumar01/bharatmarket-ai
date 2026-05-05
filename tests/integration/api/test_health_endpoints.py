"""Tests for health check endpoints - liveness, readiness, root."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch, PropertyMock
from apps.backend.api import main
from apps.backend.api.main import root, liveness_probe, readiness_probe
import apps.backend.api.main as main_module


class TestRootEndpoint:
    """Tests for root/health endpoint."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_health_root(self):
        """
        BEHAVIOR_ID: HEALTH_001
        BEHAVIOR: Health root endpoint returns running status
        """
        result = await root()
        assert result["status"] == "running"
        assert "message" in result

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_app_root_endpoint(self):
        """
        BEHAVIOR_ID: HEALTH_002
        BEHAVIOR: App root endpoint returns BharatMarket message
        """
        result = await root()
        assert result["status"] == "running"
        assert "BharatMarket" in result["message"]

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_root_endpoint_executable(self):
        """
        BEHAVIOR_ID: HEALTH_003
        BEHAVIOR: Root endpoint function is executable
        """
        result = await root()
        assert result["status"] == "running"
        assert "BharatMarket" in result["message"]
        assert result["version"] == "0.1.0"


class TestLivenessProbe:
    """Tests for liveness probe endpoint."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_liveness_probe(self):
        """
        BEHAVIOR_ID: HEALTH_004
        BEHAVIOR: Liveness probe returns alive status
        """
        result = await liveness_probe()
        assert result["status"] == "alive"
        assert "timestamp" in result

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_liveness_probe_executable(self):
        """
        BEHAVIOR_ID: HEALTH_005
        BEHAVIOR: Liveness probe function is executable
        """
        result = await liveness_probe()
        assert result["status"] == "alive"
        assert "timestamp" in result


class TestReadinessProbe:
    """Tests for readiness probe endpoint."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    @patch.object(main, "_check_redis", return_value="ok")
    @patch.object(main, "_check_neo4j", return_value="not_configured")
    @patch.object(main, "_check_postgres", return_value="ok")
    async def test_readiness_probe_healthy(self, mock_postgres, mock_neo4j, mock_redis):
        """
        BEHAVIOR_ID: HEALTH_006
        BEHAVIOR: Readiness probe with healthy dependencies returns healthy
        """
        result = await readiness_probe()
        assert result["status"] == "healthy"
        assert result["dependencies"]["redis"] == "ok"
        assert result["dependencies"]["postgres"] == "ok"

    @pytest.mark.integration
    @pytest.mark.asyncio
    @patch.object(main, "_check_redis", return_value="error")
    @patch.object(main, "_check_neo4j", return_value="error")
    @patch.object(main, "_check_postgres", return_value="error")
    async def test_readiness_probe_unhealthy(self, mock_postgres, mock_neo4j, mock_redis):
        """
        BEHAVIOR_ID: HEALTH_007
        BEHAVIOR: Readiness probe with unhealthy dependencies raises 503
        """
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await main_module.readiness_probe()
        assert exc_info.value.status_code == 503

    @pytest.mark.integration
    @pytest.mark.asyncio
    @patch.object(main, "_check_redis", return_value="error")
    @patch.object(main, "_check_neo4j", return_value="ok")
    @patch.object(main, "_check_postgres", return_value="ok")
    async def test_readiness_probe_degraded_not_fail(self, mock_postgres, mock_neo4j, mock_redis):
        """
        BEHAVIOR_ID: HEALTH_008
        BEHAVIOR: Readiness probe with degraded status returns status without failure
        """
        result = await readiness_probe(fail_on_degraded=False)
        assert result["status"] in ["healthy", "degraded", "unhealthy"]
