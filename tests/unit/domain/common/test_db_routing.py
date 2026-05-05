"""Risk-based comprehensive tests for Database Routing.

Risk Score: 0.85 (Read/write routing - high failure impact)
Focus: URL normalization, engine creation, primary/replica routing, failover
"""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.infrastructure.db_routing import (
    DatabaseRoutingManager,
    close_routing_manager,
    get_primary_engine,
    get_replica_engine,
    get_routing_manager,
)

# ============================================================================
# A. URL NORMALIZATION
# ============================================================================


class TestURLNormalization:
    """CRITICAL: URL normalization must handle various formats."""

    def test_normalizes_postgresql_url(self):
        """
        BEHAVIOR_ID: DBROUTE_001
        BEHAVIOR: Must normalize postgresql:// URLs.
        """
        manager = DatabaseRoutingManager()
        url = "postgresql://user:pass@localhost/db"
        result = manager._normalize_url(url)
        assert result == "postgresql+asyncpg://user:pass@localhost/db"

    def test_normalizes_postgres_url(self):
        """
        BEHAVIOR_ID: DBROUTE_002
        BEHAVIOR: Must normalize postgres:// URLs.
        """
        manager = DatabaseRoutingManager()
        url = "postgres://user:pass@localhost/db"
        result = manager._normalize_url(url)
        assert result == "postgresql+asyncpg://user:pass@localhost/db"

    def test_preserves_asyncpg_url(self):
        """
        BEHAVIOR_ID: DBROUTE_003
        BEHAVIOR: Must preserve already-asyncpg URLs.
        """
        manager = DatabaseRoutingManager()
        url = "postgresql+asyncpg://user:pass@localhost/db"
        result = manager._normalize_url(url)
        assert result == url

    def test_handles_whitespace(self):
        """
        BEHAVIOR_ID: DBROUTE_004
        BEHAVIOR: Must strip whitespace from URLs.
        """
        manager = DatabaseRoutingManager()
        url = "  postgresql://localhost/db  "
        result = manager._normalize_url(url)
        assert result == "postgresql+asyncpg://localhost/db"

    def test_handles_empty_url(self):
        """
        BEHAVIOR_ID: DBROUTE_005
        BEHAVIOR: Must handle empty/None URLs.
        """
        manager = DatabaseRoutingManager()
        assert manager._normalize_url(None) == ""
        assert manager._normalize_url("") == ""


# ============================================================================
# B. ENGINE CREATION
# ============================================================================


class TestEngineCreation:
    """CRITICAL: Engine creation must set proper parameters."""

    def test_creates_engine_with_pool_pre_ping(self):
        """
        BEHAVIOR_ID: DBROUTE_006
        BEHAVIOR: Engine must have pool_pre_ping enabled.
        """
        with patch("apps.backend.domain.common.db_routing.create_async_engine") as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine

            manager = DatabaseRoutingManager()
            url = "postgresql+asyncpg://localhost/db"
            engine = manager._create_engine(url)

            call_kwargs = mock_create.call_args.kwargs
            assert call_kwargs["pool_pre_ping"] is True

    def test_creates_engine_with_connect_timeout(self):
        """
        BEHAVIOR_ID: DBROUTE_007
        BEHAVIOR: Engine must have connection timeout.
        """
        with patch("apps.backend.domain.common.db_routing.create_async_engine") as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine

            manager = DatabaseRoutingManager()
            url = "postgresql+asyncpg://localhost/db"
            engine = manager._create_engine(url)

            call_kwargs = mock_create.call_args.kwargs
            assert "connect_args" in call_kwargs
            assert call_kwargs["connect_args"]["timeout"] == 5

    def test_primary_has_larger_pool(self):
        """
        BEHAVIOR_ID: DBROUTE_008
        BEHAVIOR: Primary engine should have larger pool.
        """
        with patch("apps.backend.domain.common.db_routing.create_async_engine") as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine

            manager = DatabaseRoutingManager()
            url = "postgresql+asyncpg://localhost/db"

            # Primary engine
            manager._create_engine(url, pool_size=15, is_primary=True)
            primary_kwargs = mock_create.call_args.kwargs

            # Reset mock
            mock_create.reset_mock()

            # Replica engine
            manager._create_engine(url, pool_size=10, is_primary=False)
            replica_kwargs = mock_create.call_args.kwargs

            assert primary_kwargs.get("pool_size") > replica_kwargs.get("pool_size")

    def test_uses_null_pool_in_test_mode(self):
        """
        BEHAVIOR_ID: DBROUTE_009
        BEHAVIOR: Must use NullPool in test mode.
        """
        with patch.dict(os.environ, {"TEST_MODE": "true"}):
            with patch("apps.backend.domain.common.db_routing.create_async_engine") as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine

                manager = DatabaseRoutingManager()
                url = "postgresql+asyncpg://localhost/db"
                engine = manager._create_engine(url)

                call_kwargs = mock_create.call_args.kwargs
                # Check poolclass is NullPool by class name (avoid importing DB modules in unit tests)
                assert call_kwargs["poolclass"].__name__ == "NullPool"


# ============================================================================
# C. INITIALIZATION
# ============================================================================


class TestInitialization:
    """CRITICAL: Initialization must set up primary and replicas."""

    @pytest.mark.asyncio
    async def test_initializes_primary_engine(self):
        """
        BEHAVIOR_ID: DBROUTE_010
        BEHAVIOR: Must initialize primary engine.
        """
        manager = DatabaseRoutingManager()

        with patch.object(
            manager, "_normalize_url", return_value="postgresql+asyncpg://localhost/db"
        ):
            with patch.object(manager, "_create_engine") as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine

                await manager.initialize()

                assert manager._primary_engine is not None
                mock_create.assert_called()

    @pytest.mark.asyncio
    async def test_initializes_replica_engines(self):
        """
        BEHAVIOR_ID: DBROUTE_011
        BEHAVIOR: Must initialize replica engines.
        """
        manager = DatabaseRoutingManager()

        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://localhost/db"
        mock_settings.database_replica_urls = [
            "postgresql://replica1/db",
            "postgresql://replica2/db",
        ]
        manager.settings = mock_settings

        with patch.object(
            manager, "_normalize_url", return_value="postgresql+asyncpg://localhost/db"
        ):
            with patch.object(manager, "_create_engine") as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine

                await manager.initialize()

                # Should create engines for 1 primary + 2 replicas
                assert mock_create.call_count >= 3

    @pytest.mark.asyncio
    async def test_uses_primary_as_replica_if_no_replicas(self):
        """
        BEHAVIOR_ID: DBROUTE_012
        BEHAVIOR: Must use primary as replica if no replicas configured.
        """
        manager = DatabaseRoutingManager()

        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://localhost/db"
        mock_settings.database_replica_urls = []
        manager.settings = mock_settings

        with patch.object(
            manager, "_normalize_url", return_value="postgresql+asyncpg://localhost/db"
        ):
            with patch.object(manager, "_create_engine") as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine

                await manager.initialize()

                assert len(manager._replica_engines) >= 1


# ============================================================================
# D. PRIMARY/REPLICA ROUTING
# ============================================================================


class TestPrimaryReplicaRouting:
    """CRITICAL: Must route reads and writes correctly."""

    def test_get_primary_returns_primary_engine(self):
        """
        BEHAVIOR_ID: DBROUTE_013
        BEHAVIOR: get_primary must return primary engine.
        """
        manager = DatabaseRoutingManager()
        mock_engine = MagicMock()
        manager._primary_engine = mock_engine

        result = manager.get_primary()

        assert result is mock_engine

    def test_get_primary_raises_if_not_initialized(self):
        """
        BEHAVIOR_ID: DBROUTE_014
        BEHAVIOR: get_primary must raise if not initialized.
        """
        manager = DatabaseRoutingManager()
        manager._primary_engine = None

        with pytest.raises(RuntimeError):
            manager.get_primary()
        assert True  # Verify exception was raised

    def test_get_replica_returns_replica_engine(self):
        """
        BEHAVIOR_ID: DBROUTE_015
        BEHAVIOR: get_replica must return replica engine.
        """
        manager = DatabaseRoutingManager()
        mock_engine1 = MagicMock()
        mock_engine2 = MagicMock()
        manager._replica_engines = [mock_engine1, mock_engine2]

        result1 = manager.get_replica()
        result2 = manager.get_replica()

        assert result1 in [mock_engine1, mock_engine2]
        assert result2 in [mock_engine1, mock_engine2]

    def test_get_replica_round_robins(self):
        """
        BEHAVIOR_ID: DBROUTE_016
        BEHAVIOR: get_replica must round-robin between replicas.
        """
        manager = DatabaseRoutingManager()
        mock_engine1 = MagicMock()
        mock_engine2 = MagicMock()
        manager._replica_engines = [mock_engine1, mock_engine2]
        manager._replica_index = 0

        result1 = manager.get_replica()
        result2 = manager.get_replica()
        result3 = manager.get_replica()

        # Should cycle through engines
        assert result1 is mock_engine1
        assert result2 is mock_engine2
        assert result3 is mock_engine1  # Wraps around

    def test_get_replica_raises_if_no_replicas(self):
        """
        BEHAVIOR_ID: DBROUTE_017
        BEHAVIOR: get_replica must raise if no replicas.
        """
        manager = DatabaseRoutingManager()
        manager._replica_engines = []

        with pytest.raises(RuntimeError):
            manager.get_replica()
        assert True  # Verify exception was raised


# ============================================================================
# E. SINGLETON MANAGEMENT
# ============================================================================


class TestSingletonManagement:
    """HIGH: Must manage singleton routing manager."""

    @pytest.mark.asyncio
    async def test_get_routing_manager_creates_singleton(self):
        """
        BEHAVIOR_ID: DBROUTE_018
        BEHAVIOR: get_routing_manager must create singleton.
        """
        with patch("apps.backend.domain.common.db_routing._routing_manager", None):
            with patch.object(DatabaseRoutingManager, "initialize", new_callable=AsyncMock):
                manager1 = await get_routing_manager()
                manager2 = await get_routing_manager()

                assert manager1 is manager2

    @pytest.mark.asyncio
    async def test_close_routing_manager_disposes_engines(self):
        """
        BEHAVIOR_ID: DBROUTE_019
        BEHAVIOR: close must dispose all engines.
        """
        mock_manager = MagicMock()
        mock_manager.close = AsyncMock()

        with patch("apps.backend.domain.common.db_routing._routing_manager", mock_manager):
            await close_routing_manager()

            mock_manager.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_primary_engine_requires_initialization(self):
        """
        BEHAVIOR_ID: DBROUTE_020
        BEHAVIOR: get_primary_engine must require initialization.
        """
        with patch("apps.backend.domain.common.db_routing._routing_manager", None):
            with pytest.raises(RuntimeError):
                get_primary_engine()

    @pytest.mark.asyncio
    async def test_get_replica_engine_requires_initialization(self):
        """
        BEHAVIOR_ID: DBROUTE_021
        BEHAVIOR: get_replica_engine must require initialization.
        """
        with patch("apps.backend.domain.common.db_routing._routing_manager", None):
            with pytest.raises(RuntimeError):
                get_replica_engine()


# ============================================================================
# F. CLEANUP
# ============================================================================


class TestCleanup:
    """HIGH: Must clean up resources properly."""

    @pytest.mark.asyncio
    async def test_close_disposes_primary_engine(self):
        """
        BEHAVIOR_ID: DBROUTE_022
        BEHAVIOR: close must dispose primary engine.
        """
        manager = DatabaseRoutingManager()
        mock_primary = AsyncMock()
        manager._primary_engine = mock_primary

        await manager.close()

        mock_primary.dispose.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_disposes_replica_engines(self):
        """
        BEHAVIOR_ID: DBROUTE_023
        BEHAVIOR: close must dispose replica engines.
        """
        manager = DatabaseRoutingManager()
        mock_replica1 = AsyncMock()
        mock_replica2 = AsyncMock()
        manager._replica_engines = [mock_replica1, mock_replica2]

        await manager.close()

        mock_replica1.dispose.assert_called_once()
        mock_replica2.dispose.assert_called_once()


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================


class TestContractCompliance:
    """API contract stability."""

    def test_normalize_url_returns_string(self):
        """CRITICAL: _normalize_url must return string."""
        manager = DatabaseRoutingManager()
        result = manager._normalize_url("postgresql://localhost/db")
        assert isinstance(result, str)

    def test_get_replica_returns_async_engine(self):
        """CRITICAL: get_replica must return AsyncEngine."""
        manager = DatabaseRoutingManager()
        mock_engine = MagicMock()
        manager._replica_engines = [mock_engine]

        result = manager.get_replica()
        assert result is mock_engine
