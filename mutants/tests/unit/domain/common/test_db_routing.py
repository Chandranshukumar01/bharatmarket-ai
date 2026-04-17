"""Tests for db_routing.py (backend/domain/common/db_routing.py).

Read/Write database routing for PostgreSQL read replicas tests.
"""
import pytest
import os
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.common.db_routing import (
    DatabaseRoutingManager,
    get_routing_manager,
    close_routing_manager,
    get_primary_engine,
    get_replica_engine,
)


@pytest.mark.unit
def test_database_routing_manager_init():
    """Test DatabaseRoutingManager initialization."""
    manager = DatabaseRoutingManager()
    
    assert manager._primary_engine is None
    assert manager._replica_engines == []
    assert manager._replica_index == 0


@pytest.mark.unit
def test_normalize_url_already_asyncpg():
    """Test URL normalization when already asyncpg format."""
    manager = DatabaseRoutingManager()
    url = "postgresql+asyncpg://user:pass@localhost/db"
    
    result = manager._normalize_url(url)
    
    assert result == url


@pytest.mark.unit
def test_normalize_url_postgresql():
    """Test URL normalization from postgresql to asyncpg."""
    manager = DatabaseRoutingManager()
    url = "postgresql://user:pass@localhost/db"
    
    result = manager._normalize_url(url)
    
    assert result == "postgresql+asyncpg://user:pass@localhost/db"


@pytest.mark.unit
def test_normalize_url_postgres():
    """Test URL normalization from postgres to asyncpg."""
    manager = DatabaseRoutingManager()
    url = "postgres://user:pass@localhost/db"
    
    result = manager._normalize_url(url)
    
    assert result == "postgresql+asyncpg://user:pass@localhost/db"


@pytest.mark.unit
def test_normalize_url_empty():
    """Test URL normalization with empty string."""
    manager = DatabaseRoutingManager()
    
    result = manager._normalize_url("")
    
    assert result == ""


@pytest.mark.unit
def test_normalize_url_none():
    """Test URL normalization with None."""
    manager = DatabaseRoutingManager()
    
    result = manager._normalize_url(None)
    
    assert result == ""


@pytest.mark.unit
@pytest.mark.asyncio
async def test_initialize_primary_only():
    """Test initialization with only primary database."""
    manager = DatabaseRoutingManager()
    
    with patch.object(manager, 'settings') as mock_settings:
        mock_settings.database_url = "postgresql://user:pass@localhost/db"
        mock_settings.database_replica_urls = []
        
        with patch('backend.domain.common.db_routing.create_async_engine') as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine
            
            await manager.initialize()
            
            assert manager._primary_engine is not None
            assert len(manager._replica_engines) == 1  # Primary used as replica


@pytest.mark.unit
@pytest.mark.asyncio
async def test_initialize_with_replicas():
    """Test initialization with multiple replicas."""
    manager = DatabaseRoutingManager()
    
    with patch.object(manager, 'settings') as mock_settings:
        mock_settings.database_url = "postgresql://user:pass@primary/db"
        mock_settings.database_replica_urls = [
            "postgresql://user:pass@replica1/db",
            "postgresql://user:pass@replica2/db"
        ]
        
        with patch('backend.domain.common.db_routing.create_async_engine') as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine
            
            await manager.initialize()
            
            assert manager._primary_engine is not None
            assert len(manager._replica_engines) == 2


@pytest.mark.unit
@pytest.mark.asyncio
async def test_initialize_test_mode():
    """Test initialization in test mode."""
    manager = DatabaseRoutingManager()
    
    with patch.dict(os.environ, {"TEST_MODE": "true"}):
        with patch.object(manager, 'settings') as mock_settings:
            mock_settings.database_url = "postgresql://user:pass@localhost/db"
            mock_settings.database_replica_urls = []
            
            with patch('backend.domain.common.db_routing.create_async_engine') as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine
                
                await manager.initialize()
                
                # Check that NullPool was used
                call_kwargs = mock_create.call_args[1]
                assert "poolclass" in call_kwargs


@pytest.mark.unit
def test_get_primary_not_initialized():
    """Test get_primary when not initialized."""
    manager = DatabaseRoutingManager()
    
    with pytest.raises(RuntimeError, match="Primary database not initialized"):
        manager.get_primary()


@pytest.mark.unit
def test_get_primary_success():
    """Test get_primary when initialized."""
    manager = DatabaseRoutingManager()
    mock_engine = MagicMock()
    manager._primary_engine = mock_engine
    
    result = manager.get_primary()
    
    assert result == mock_engine


@pytest.mark.unit
def test_get_replica_not_initialized():
    """Test get_replica when not initialized."""
    manager = DatabaseRoutingManager()
    
    with pytest.raises(RuntimeError, match="No replica databases available"):
        manager.get_replica()


@pytest.mark.unit
def test_get_replica_round_robin():
    """Test get_replica round-robin selection."""
    manager = DatabaseRoutingManager()
    
    mock_engine1 = MagicMock()
    mock_engine2 = MagicMock()
    manager._replica_engines = [mock_engine1, mock_engine2]
    manager._replica_index = 0
    
    # First call
    result1 = manager.get_replica()
    assert result1 == mock_engine1
    assert manager._replica_index == 1
    
    # Second call
    result2 = manager.get_replica()
    assert result2 == mock_engine2
    assert manager._replica_index == 0  # Wrapped around


@pytest.mark.unit
@pytest.mark.asyncio
async def test_close():
    """Test closing all engines."""
    manager = DatabaseRoutingManager()
    
    mock_primary = MagicMock()
    mock_primary.dispose = AsyncMock()
    manager._primary_engine = mock_primary
    
    mock_replica = MagicMock()
    mock_replica.dispose = AsyncMock()
    manager._replica_engines = [mock_replica]
    
    await manager.close()
    
    mock_primary.dispose.assert_called_once()
    mock_replica.dispose.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_routing_manager_singleton():
    """Test get_routing_manager returns singleton."""
    with patch('backend.domain.common.db_routing._routing_manager', None):
        with patch.object(DatabaseRoutingManager, 'initialize', new_callable=AsyncMock):
            manager1 = await get_routing_manager()
            manager2 = await get_routing_manager()
            
            assert manager1 is manager2


@pytest.mark.unit
@pytest.mark.asyncio
async def test_close_routing_manager():
    """Test close_routing_manager."""
    mock_manager = MagicMock()
    mock_manager.close = AsyncMock()
    
    with patch('backend.domain.common.db_routing._routing_manager', mock_manager):
        await close_routing_manager()
        
        mock_manager.close.assert_called_once()


@pytest.mark.unit
def test_get_primary_engine_not_initialized():
    """Test get_primary_engine when routing manager not initialized."""
    with patch('backend.domain.common.db_routing._routing_manager', None):
        with pytest.raises(RuntimeError, match="Routing manager not initialized"):
            get_primary_engine()


@pytest.mark.unit
def test_get_replica_engine_not_initialized():
    """Test get_replica_engine when routing manager not initialized."""
    with patch('backend.domain.common.db_routing._routing_manager', None):
        with pytest.raises(RuntimeError, match="Routing manager not initialized"):
            get_replica_engine()


@pytest.mark.unit
def test_create_engine_kwargs():
    """Test engine creation kwargs."""
    manager = DatabaseRoutingManager()
    
    with patch('backend.domain.common.db_routing.create_async_engine') as mock_create:
        mock_create.return_value = MagicMock()
        
        manager._create_engine(
            "postgresql+asyncpg://user:pass@localhost/db",
            pool_size=10,
            is_primary=True
        )
        
        call_args = mock_create.call_args
        assert call_args[0][0] == "postgresql+asyncpg://user:pass@localhost/db"
        assert call_args[1]["pool_pre_ping"] is True
        assert call_args[1]["pool_size"] == 10
