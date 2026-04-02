"""Comprehensive tests for clients.py and glitchtip_config.py - Phase 6+ coverage uplift.

Targets:
- clients.py (188 lines, 0% -> 60%+)
- glitchtip_config.py (73 lines, 0% -> 80%+)
"""

import pytest
from unittest.mock import MagicMock, patch, ANY
import asyncio


# ============================================================================
# GlitchTip Config Tests
# ============================================================================

class TestGlitchTipConfigGetDsn:
    """Tests for get_dsn method."""

    def test_get_dsn_glitchtip(self):
        """Test getting GlitchTip DSN."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {'GLITCHTIP_DSN': 'https://glitchtip.example.com/1'}):
            result = GlitchTipConfig.get_dsn()
            
            assert result == 'https://glitchtip.example.com/1'

    def test_get_dsn_sentry_fallback(self):
        """Test getting Sentry DSN as fallback."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {'SENTRY_DSN': 'https://sentry.example.com/1'}):
            result = GlitchTipConfig.get_dsn()
            
            assert result == 'https://sentry.example.com/1'

    def test_get_dsn_not_configured(self):
        """Test when DSN is not configured."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {}, clear=True):
            result = GlitchTipConfig.get_dsn()
            
            assert result is None


class TestGlitchTipConfigIsConfigured:
    """Tests for is_configured method."""

    def test_is_configured_true(self):
        """Test when configured."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {'GLITCHTIP_DSN': 'https://example.com/1'}):
            result = GlitchTipConfig.is_configured()
            
            assert result is True

    def test_is_configured_false(self):
        """Test when not configured."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {}, clear=True):
            result = GlitchTipConfig.is_configured()
            
            assert result is False


class TestGlitchTipConfigGetSdkConfig:
    """Tests for get_sdk_config method."""

    def test_get_sdk_config_configured(self):
        """Test getting SDK config when configured."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        env_vars = {
            'GLITCHTIP_DSN': 'https://example.com/1',
            'GLITCHTIP_TRACES_SAMPLE_RATE': '0.5',
            'GLITCHTIP_PROFILES_SAMPLE_RATE': '0.3',
            'APP_ENV': 'production',
            'VERSION': '1.0.0'
        }
        
        with patch.dict('os.environ', env_vars):
            result = GlitchTipConfig.get_sdk_config()
            
            assert result['dsn'] == 'https://example.com/1'
            assert result['traces_sample_rate'] == 0.5
            assert result['profiles_sample_rate'] == 0.3
            assert result['environment'] == 'production'
            assert result['release'] == '1.0.0'

    def test_get_sdk_config_not_configured(self):
        """Test getting SDK config when not configured."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {}, clear=True):
            result = GlitchTipConfig.get_sdk_config()
            
            assert result == {}

    def test_get_sdk_config_defaults(self):
        """Test getting SDK config with default values."""
        from backend.services.glitchtip_config import GlitchTipConfig
        
        with patch.dict('os.environ', {'GLITCHTIP_DSN': 'https://example.com/1'}):
            result = GlitchTipConfig.get_sdk_config()
            
            assert result['traces_sample_rate'] == 0.1  # Default
            assert result['profiles_sample_rate'] == 0.1  # Default
            assert result['environment'] == 'development'  # Default
            assert result['release'] == '0.1.0'  # Default


class TestInitGlitchtip:
    """Tests for init_glitchtip function."""

    def test_init_glitchtip_not_configured(self):
        """Test init when not configured."""
        from backend.services.glitchtip_config import init_glitchtip
        
        with patch.dict('os.environ', {}, clear=True):
            result = init_glitchtip()
            
            assert result is None

    def test_init_glitchtip_configured(self):
        """Test init when configured."""
        from backend.services.glitchtip_config import init_glitchtip
        
        with patch.dict('os.environ', {'GLITCHTIP_DSN': 'https://example.com/1'}):
            with patch('sentry_sdk.init') as mock_init:
                result = init_glitchtip()
                
                mock_init.assert_called_once()
                assert result is not None


class TestInitErrorTracking:
    """Tests for init_error_tracking alias."""

    def test_init_error_tracking_alias(self):
        """Test that init_error_tracking is an alias for init_glitchtip."""
        from backend.services.glitchtip_config import init_error_tracking, init_glitchtip
        
        assert init_error_tracking is init_glitchtip


# ============================================================================
# Clients Tests
# ============================================================================

class TestClientGetters:
    """Tests for client getter functions."""

    def test_get_postgres_pool(self):
        """Test get_postgres_pool delegates to infrastructure."""
        from backend.services.clients import get_postgres_pool
        
        with patch('backend.services.clients._get_postgres_infra') as mock_get:
            mock_pool = MagicMock()
            mock_get.return_value = mock_pool
            
            result = get_postgres_pool()
            
            assert result == mock_pool
            mock_get.assert_called_once()

    def test_get_redis_client(self):
        """Test get_redis_client delegates to infrastructure."""
        from backend.services.clients import get_redis_client
        
        with patch('backend.services.clients._get_redis_infra') as mock_get:
            mock_client = MagicMock()
            mock_get.return_value = mock_client
            
            result = get_redis_client()
            
            assert result == mock_client
            mock_get.assert_called_once()

    def test_get_neo4j_driver(self):
        """Test get_neo4j_driver delegates to infrastructure."""
        from backend.services.clients import get_neo4j_driver
        
        with patch('backend.services.clients._get_neo4j_infra') as mock_get:
            mock_driver = MagicMock()
            mock_get.return_value = mock_driver
            
            result = get_neo4j_driver()
            
            assert result == mock_driver
            mock_get.assert_called_once()

    def test_get_async_neo4j_driver(self):
        """Test get_async_neo4j_driver delegates to infrastructure."""
        from backend.services.clients import get_async_neo4j_driver
        
        with patch('backend.services.clients._get_async_neo4j_infra') as mock_get:
            mock_driver = MagicMock()
            mock_get.return_value = mock_driver
            
            result = get_async_neo4j_driver()
            
            assert result == mock_driver
            mock_get.assert_called_once()


class TestClientClosers:
    """Tests for client cleanup functions."""

    def test_close_redis_client(self):
        """Test close_redis_client delegates to infrastructure."""
        from backend.services.clients import close_redis_client
        
        with patch('backend.services.clients._close_redis_infra') as mock_close:
            close_redis_client()
            
            mock_close.assert_called_once()

    def test_close_neo4j_driver(self):
        """Test close_neo4j_driver delegates to infrastructure."""
        from backend.services.clients import close_neo4j_driver
        
        with patch('backend.services.clients._close_neo4j_infra') as mock_close:
            close_neo4j_driver()
            
            mock_close.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_async_neo4j_driver(self):
        """Test close_async_neo4j_driver delegates to infrastructure."""
        from backend.services.clients import close_async_neo4j_driver
        
        with patch('backend.services.clients._close_async_neo4j_infra') as mock_close:
            mock_close.return_value = asyncio.Future()
            mock_close.return_value.set_result(None)
            
            await close_async_neo4j_driver()
            
            mock_close.assert_called_once()

    def test_close_chroma_client(self):
        """Test close_chroma_client is a no-op."""
        from backend.services.clients import close_chroma_client
        
        # Should not raise
        close_chroma_client()


class TestCloseAllClients:
    """Tests for close_all_clients function."""

    @pytest.mark.asyncio
    async def test_close_all_clients(self):
        """Test closing all clients."""
        from backend.services.clients import close_all_clients
        
        with patch('backend.services.clients.close_async_neo4j_driver') as mock_close_async_neo4j:
            mock_close_async_neo4j.return_value = asyncio.Future()
            mock_close_async_neo4j.return_value.set_result(None)
            
            with patch('backend.services.clients._close_postgres_infra') as mock_close_postgres:
                mock_close_postgres.return_value = asyncio.Future()
                mock_close_postgres.return_value.set_result(None)
                
                with patch('backend.services.clients.close_neo4j_driver') as mock_close_neo4j:
                    with patch('backend.services.clients.close_redis_client') as mock_close_redis:
                        with patch('backend.services.clients.close_chroma_client') as mock_close_chroma:
                            with patch('backend.services.clients.logger') as mock_logger:
                                await close_all_clients()
                                
                                mock_close_async_neo4j.assert_called_once()
                                mock_close_postgres.assert_called_once()
                                mock_close_neo4j.assert_called_once()
                                mock_close_redis.assert_called_once()
                                mock_close_chroma.assert_called_once()
                                mock_logger.info.assert_called()

    @pytest.mark.asyncio
    async def test_close_all_clients_error_handling(self):
        """Test error handling when closing clients."""
        from backend.services.clients import close_all_clients
        
        with patch('backend.services.clients.close_async_neo4j_driver') as mock_close_async_neo4j:
            mock_close_async_neo4j.side_effect = Exception("Neo4j error")
            
            with patch('backend.services.clients._close_postgres_infra') as mock_close_postgres:
                mock_close_postgres.return_value = asyncio.Future()
                mock_close_postgres.return_value.set_result(None)
                
                with patch('backend.services.clients.close_neo4j_driver') as mock_close_neo4j:
                    with patch('backend.services.clients.close_redis_client') as mock_close_redis:
                        with patch('backend.services.clients.close_chroma_client') as mock_close_chroma:
                            with patch('backend.services.clients.logger') as mock_logger:
                                await close_all_clients()
                                
                                # Should log error but continue
                                mock_logger.error.assert_called()


class TestClearRedisCacheGlobal:
    """Tests for clear_redis_cache_global function."""

    @pytest.mark.asyncio
    async def test_clear_redis_cache_async(self):
        """Test clearing Redis cache with async client."""
        from backend.services.clients import clear_redis_cache_global
        
        mock_client = MagicMock()
        mock_client.flushdb = AsyncMock()
        
        with patch('backend.services.clients.get_redis_client', return_value=mock_client):
            with patch('backend.services.clients.logger') as mock_logger:
                await clear_redis_cache_global()
                
                mock_client.flushdb.assert_called_once()
                mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_clear_redis_cache_sync(self):
        """Test clearing Redis cache with sync client."""
        from backend.services.clients import clear_redis_cache_global
        
        mock_client = MagicMock()
        mock_client.flushdb = MagicMock()  # Not async
        
        with patch('backend.services.clients.get_redis_client', return_value=mock_client):
            with patch('backend.services.clients.logger') as mock_logger:
                await clear_redis_cache_global()
                
                mock_client.flushdb.assert_called_once()
                mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_clear_redis_cache_no_client(self):
        """Test clearing when no Redis client."""
        from backend.services.clients import clear_redis_cache_global
        
        with patch('backend.services.clients.get_redis_client', return_value=None):
            # Should not raise
            await clear_redis_cache_global()

    @pytest.mark.asyncio
    async def test_clear_redis_cache_error(self):
        """Test error handling when clearing cache."""
        from backend.services.clients import clear_redis_cache_global
        
        mock_client = MagicMock()
        mock_client.flushdb = AsyncMock(side_effect=Exception("Redis error"))
        
        with patch('backend.services.clients.get_redis_client', return_value=mock_client):
            with patch('backend.services.clients.logger') as mock_logger:
                await clear_redis_cache_global()
                
                mock_logger.error.assert_called_once()


class TestResetAllFactories:
    """Tests for reset_all_factories function."""

    def test_reset_all_factories(self):
        """Test resetting all client factories."""
        from backend.services.clients import reset_all_factories
        
        with patch('backend.services.clients.RedisClientFactory') as mock_redis_factory:
            with patch('backend.services.clients.PostgresPoolFactory') as mock_postgres_factory:
                with patch('backend.services.clients.Neo4jDriverFactory') as mock_neo4j_factory:
                    with patch('backend.services.clients.logger') as mock_logger:
                        reset_all_factories()
                        
                        mock_redis_factory.reset.assert_called_once()
                        mock_postgres_factory.reset.assert_called_once()
                        mock_neo4j_factory.reset.assert_called_once()
                        mock_logger.info.assert_called_once()


class TestCacheClear:
    """Tests for cache_clear functionality."""

    def test_redis_cache_clear(self):
        """Test Redis client cache_clear."""
        from backend.services.clients import get_redis_client
        
        with patch('backend.services.clients.RedisClientFactory') as mock_factory:
            get_redis_client.cache_clear()
            
            mock_factory.reset.assert_called_once()

    def test_neo4j_cache_clear(self):
        """Test Neo4j driver cache_clear."""
        from backend.services.clients import get_neo4j_driver
        
        with patch('backend.services.clients.Neo4jDriverFactory') as mock_factory:
            get_neo4j_driver.cache_clear()
            
            mock_factory.reset.assert_called_once()

    def test_chroma_cache_clear(self):
        """Test Chroma client cache_clear is no-op."""
        from backend.services.clients import get_chroma_client
        
        # Should not raise
        get_chroma_client.cache_clear()


class TestGetContainerClient:
    """Tests for deprecated get_container_client function."""

    def test_get_container_client_redis(self):
        """Test deprecated get_container_client for redis."""
        from backend.services.clients import get_container_client
        
        with patch('backend.services.clients.get_redis_client') as mock_get:
            with pytest.warns(DeprecationWarning):
                result = get_container_client("redis_client")
                
                mock_get.assert_called_once()

    def test_get_container_client_neo4j(self):
        """Test deprecated get_container_client for neo4j."""
        from backend.services.clients import get_container_client
        
        with patch('backend.services.clients.get_neo4j_driver') as mock_get:
            with pytest.warns(DeprecationWarning):
                result = get_container_client("neo4j_driver")
                
                mock_get.assert_called_once()

    def test_get_container_client_async_neo4j(self):
        """Test deprecated get_container_client for async neo4j."""
        from backend.services.clients import get_container_client
        
        with patch('backend.services.clients.get_async_neo4j_driver') as mock_get:
            with pytest.warns(DeprecationWarning):
                result = get_container_client("async_neo4j_driver")
                
                mock_get.assert_called_once()

    def test_get_container_client_unknown(self):
        """Test deprecated get_container_client for unknown service."""
        from backend.services.clients import get_container_client
        
        with pytest.warns(DeprecationWarning):
            result = get_container_client("unknown")
            
            assert result is None


class TestGetChromaClient:
    """Tests for get_chroma_client function."""

    def test_get_chroma_client_import_error(self):
        """Test when chromadb import fails."""
        from backend.services.clients import get_chroma_client
        
        with patch.dict('sys.modules', {'chromadb': None}):
            result = get_chroma_client()
            
            assert result is None

    def test_get_chroma_client_not_configured(self):
        """Test when chroma not configured."""
        from backend.services.clients import get_chroma_client
        
        with patch('backend.services.clients.get_settings') as mock_settings:
            mock_settings.return_value.chroma_persist_directory = None
            
            with patch.dict('sys.modules', {'chromadb': MagicMock()}):
                result = get_chroma_client()
                
                assert result is None

    def test_get_chroma_client_success(self):
        """Test successful chroma client creation."""
        from backend.services.clients import get_chroma_client
        
        mock_chromadb = MagicMock()
        mock_client = MagicMock()
        mock_chromadb.PersistentClient.return_value = mock_client
        
        with patch('backend.services.clients.get_settings') as mock_settings:
            mock_settings.return_value.chroma_persist_directory = "/path/to/chroma"
            
            with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
                result = get_chroma_client()
                
                assert result == mock_client
                mock_chromadb.PersistentClient.assert_called_once_with(path="/path/to/chroma")

    def test_get_chroma_client_error(self):
        """Test error handling when creating chroma client."""
        from backend.services.clients import get_chroma_client
        
        mock_chromadb = MagicMock()
        mock_chromadb.PersistentClient.side_effect = Exception("Chroma error")
        
        with patch('backend.services.clients.get_settings') as mock_settings:
            mock_settings.return_value.chroma_persist_directory = "/path/to/chroma"
            
            with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
                result = get_chroma_client()
                
                assert result is None

    def test_get_chroma_client_custom_directory(self):
        """Test chroma client with custom directory."""
        from backend.services.clients import get_chroma_client
        
        mock_chromadb = MagicMock()
        mock_client = MagicMock()
        mock_chromadb.PersistentClient.return_value = mock_client
        
        with patch('backend.services.clients.get_settings') as mock_settings:
            mock_settings.return_value.chroma_persist_directory = "/default/path"
            
            with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
                result = get_chroma_client("/custom/path")
                
                # Custom path should override
                mock_chromadb.PersistentClient.assert_called_once_with(path="/custom/path")
