"""Elite tests for sqlite_pool - Industrial-grade coverage."""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock, MagicMock
import sqlite3
import threading
import time


@pytest.mark.unit
class TestSQLitePool:
    """Elite tests for SQLite connection pool functions."""
    
    @pytest.mark.unit
    def test_sqlite_pragmas_configuration(self):
        """Test SQLite PRAGMAs configuration."""
        from backend.core.db.sqlite_pool import SQLITE_PRAGMAS
        
        # Should have production PRAGMAs configured
        assert len(SQLITE_PRAGMAS) >= 7
        
        # Check key PRAGMAs
        pragma_dict = dict(SQLITE_PRAGMAS)
        assert pragma_dict["PRAGMA journal_mode"] == "WAL"
        assert pragma_dict["PRAGMA synchronous"] == "NORMAL"
        assert pragma_dict["PRAGMA foreign_keys"] == "ON"
    
    @pytest.mark.unit
    def test_pool_config(self):
        """Test pool configuration."""
        from backend.core.db.sqlite_pool import POOL_CONFIG
        
        assert "pool_size" in POOL_CONFIG
        assert "acquisition_timeout" in POOL_CONFIG
        assert "idle_timeout" in POOL_CONFIG
        assert POOL_CONFIG["pool_size"] == 20
        assert POOL_CONFIG["acquisition_timeout"] == 15
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_init_pool(self):
        """Test pool initialization."""
        from backend.core.db import sqlite_pool
        
        # Skip if aiosqlite not available
        if not sqlite_pool.AIOSQLITE_AVAILABLE:
            pytest.skip("aiosqlite not available")
        
        # Reset pool state
        sqlite_pool._sqlite_pool = None
        
        mock_pool = MagicMock()
        # 2026 FIX: removed initialize mock as it's not present in aiosqlitepool 1.0.0
        
        with patch.object(sqlite_pool, 'SQLiteConnectionPool', return_value=mock_pool):
            result = await sqlite_pool.init_pool()
            
            assert result is not None
            # Verified: aiosqlitepool 1.0.0 init is lazy, no .initialize()
            
        # Clean up
        sqlite_pool._sqlite_pool = None
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_close_pool(self):
        """Test pool closure."""
        from backend.core.db import sqlite_pool
        
        # Skip if aiosqlite not available
        if not sqlite_pool.AIOSQLITE_AVAILABLE:
            pytest.skip("aiosqlite not available")
        
        mock_pool = MagicMock()
        mock_pool.close = AsyncMock()
        sqlite_pool._sqlite_pool = mock_pool
        
        await sqlite_pool.close_pool()
        
        mock_pool.close.assert_called_once()
        assert sqlite_pool._sqlite_pool is None
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_db_connection_pool_not_initialized(self):
        """Test getting connection when pool not initialized."""
        from backend.core.db import sqlite_pool
        
        # Skip if aiosqlite not available
        if not sqlite_pool.AIOSQLITE_AVAILABLE:
            pytest.skip("aiosqlite not available")
        
        sqlite_pool._sqlite_pool = None
        
        with pytest.raises(RuntimeError) as exc_info:
            async for _ in sqlite_pool.get_db_connection():
                pass
        
        assert "not available" in str(exc_info.value).lower()
    
    @pytest.mark.unit
    def test_is_native_async_available_false(self):
        """Test native async availability check when not available."""
        from backend.core.db import sqlite_pool
        
        # Use a fresh instance or ensure state doesn't bleed
        old_pool = sqlite_pool._sqlite_pool
        sqlite_pool._sqlite_pool = None
        
        try:
            with patch.object(sqlite_pool, 'AIOSQLITE_AVAILABLE', False):
                result = sqlite_pool.is_native_async_available()
                assert result is False
        finally:
            sqlite_pool._sqlite_pool = old_pool
    
    @pytest.mark.unit
    def test_is_native_async_available_true_service(self):
        """Test native async availability check when available."""
        from backend.core.db import sqlite_pool
        
        old_pool = sqlite_pool._sqlite_pool
        sqlite_pool._sqlite_pool = MagicMock()
        
        try:
            with patch.object(sqlite_pool, 'AIOSQLITE_AVAILABLE', True):
                result = sqlite_pool.is_native_async_available()
                assert result is True
        finally:
            sqlite_pool._sqlite_pool = old_pool
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_create_sqlite_connection(self):
        """Test creating SQLite connection."""
        from backend.core.db import sqlite_pool
        
        # Skip if aiosqlite not available
        if not sqlite_pool.AIOSQLITE_AVAILABLE:
            pytest.skip("aiosqlite not available")
        
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()
        
        # connect() must return an awaitable that resolves to mock_conn
        async def mock_connect(*args, **kwargs):
            return mock_conn
            
        with patch.object(sqlite_pool.aiosqlite, 'connect', side_effect=mock_connect):
            result = await sqlite_pool.create_sqlite_connection()
            
            assert result is mock_conn
            # Should apply PRAGMAs (7 in SQLITE_PRAGMAS + 1 explicit for foreign_keys)
            assert mock_conn.execute.call_count >= 8
