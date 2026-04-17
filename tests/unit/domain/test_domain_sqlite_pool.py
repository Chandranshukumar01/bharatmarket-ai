"""Tests for sqlite_pool.py (backend/domain/common/sqlite_pool.py).

aiosqlitepool Integration Module tests.
"""
import pytest
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch, Mock

# Mock aiosqlite before importing - BUT save original to restore after import
import sys
_original_aiosqlite = sys.modules.get('aiosqlite')
_original_aiosqlitepool = sys.modules.get('aiosqlitepool')

mock_aiosqlite = MagicMock()
mock_aiosqlite.Connection = MagicMock
# Provide sqlite_version_info to prevent SQLAlchemy dialect errors
mock_aiosqlite.sqlite_version_info = (3, 40, 0)  # Real SQLite version tuple
sys.modules['aiosqlite'] = mock_aiosqlite
sys.modules['aiosqlitepool'] = MagicMock()

from backend.domain.common import sqlite_pool
from backend.domain.common.sqlite_pool import (
    SQLITE_PRAGMAS,
    POOL_CONFIG,
    AIOSQLITE_AVAILABLE,
    init_pool,
    close_pool,
    get_db_connection,
    is_native_async_available,
)

# Restore original modules after import to prevent cross-test contamination
if _original_aiosqlite is not None:
    sys.modules['aiosqlite'] = _original_aiosqlite
else:
    sys.modules.pop('aiosqlite', None)
    
if _original_aiosqlitepool is not None:
    sys.modules['aiosqlitepool'] = _original_aiosqlitepool
else:
    sys.modules.pop('aiosqlitepool', None)


@pytest.mark.unit
def test_sqlite_pragmas_defined():
    """Test SQLITE_PRAGMAS are defined."""
    assert len(SQLITE_PRAGMAS) > 0
    
    # Check specific pragmas exist
    pragma_names = [p[0] for p in SQLITE_PRAGMAS]
    assert "PRAGMA journal_mode" in pragma_names
    assert "PRAGMA synchronous" in pragma_names
    assert "PRAGMA cache_size" in pragma_names


@pytest.mark.unit
def test_pool_config_defined():
    """Test POOL_CONFIG is defined."""
    assert "pool_size" in POOL_CONFIG
    assert "acquisition_timeout" in POOL_CONFIG
    assert "idle_timeout" in POOL_CONFIG
    
    assert POOL_CONFIG["pool_size"] == 20
    assert POOL_CONFIG["acquisition_timeout"] == 15


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_sqlite_connection():
    """Test SQLite connection creation with PRAGMAs."""
    with patch('backend.domain.common.sqlite_pool.aiosqlite') as mock_aiosqlite:
        mock_conn = AsyncMock()
        mock_aiosqlite.connect = AsyncMock(return_value=mock_conn)
        
        from backend.domain.common.sqlite_pool import create_sqlite_connection
        
        conn = await create_sqlite_connection()
        
        assert conn is not None
        mock_aiosqlite.connect.assert_called_once()
        # Check that PRAGMAs were applied
        assert mock_conn.execute.call_count >= len(SQLITE_PRAGMAS)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_init_pool_not_available():
    """Test init_pool when aiosqlite not available."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', False):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            result = await init_pool()
            
            assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_init_pool_already_initialized():
    """Test init_pool when already initialized."""
    mock_pool = MagicMock()
    
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', mock_pool):
            result = await init_pool()
            
            assert result == mock_pool


@pytest.mark.unit
@pytest.mark.asyncio
async def test_init_pool_success():
    """Test successful pool initialization."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            with patch('backend.domain.common.sqlite_pool.SQLiteConnectionPool') as mock_pool_class:
                mock_pool = AsyncMock()
                mock_pool_class.return_value = mock_pool
                
                result = await init_pool()
                
                assert result == mock_pool
                mock_pool.initialize.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_init_pool_failure():
    """Test pool initialization failure."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            with patch('backend.domain.common.sqlite_pool.SQLiteConnectionPool') as mock_pool_class:
                mock_pool_class.side_effect = Exception("Init failed")
                
                result = await init_pool()
                
                assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_close_pool():
    """Test closing the pool."""
    mock_pool = AsyncMock()
    
    with patch('backend.domain.common.sqlite_pool._sqlite_pool', mock_pool):
        await close_pool()
        
        mock_pool.close.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_close_pool_error():
    """Test close pool with error."""
    mock_pool = AsyncMock()
    mock_pool.close.side_effect = Exception("Close error")
    
    with patch('backend.domain.common.sqlite_pool._sqlite_pool', mock_pool):
        # Should not raise exception
        await close_pool()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_close_pool_none():
    """Test close pool when not initialized."""
    with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
        # Should not raise exception
        await close_pool()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_db_connection_not_available():
    """Test get_db_connection when not available."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', False):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            with pytest.raises(RuntimeError, match="aiosqlitepool not available"):
                async with get_db_connection() as conn:
                    pass


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_db_connection_pool_none():
    """Test get_db_connection when pool is None."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            with pytest.raises(RuntimeError, match="aiosqlitepool not available"):
                async with get_db_connection() as conn:
                    pass


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_db_connection_success():
    """Test successful connection acquisition."""
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    
    # Create async context manager mock
    # connection() should return the context manager directly (not a coroutine)
    mock_context = AsyncMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_context.__aexit__ = AsyncMock(return_value=None)
    mock_pool.connection = MagicMock(return_value=mock_context)  # MagicMock, not AsyncMock
    
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', mock_pool):
            async with get_db_connection() as conn:
                assert conn == mock_conn


@pytest.mark.unit
def test_is_native_async_available_true_domain():
    """Test is_native_async_available when available."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', MagicMock()):
            assert is_native_async_available() is True


@pytest.mark.unit
def test_is_native_async_available_false_no_aiosqlite():
    """Test is_native_async_available when aiosqlite not available."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', False):
        assert is_native_async_available() is False


@pytest.mark.unit
def test_is_native_async_available_false_no_pool():
    """Test is_native_async_available when pool not initialized."""
    with patch('backend.domain.common.sqlite_pool.AIOSQLITE_AVAILABLE', True):
        with patch('backend.domain.common.sqlite_pool._sqlite_pool', None):
            assert is_native_async_available() is False


@pytest.mark.unit
def test_aiosqlite_available_constant():
    """Test AIOSQLITE_AVAILABLE constant."""
    assert isinstance(AIOSQLITE_AVAILABLE, bool)
