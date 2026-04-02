"""Comprehensive tests for db.py and db_routing.py - Phase 6+ coverage uplift.

Targets:
- db.py (166 lines, 0% -> 70%+)
- db_routing.py (169 lines, 0% -> 70%+)
"""

import pytest
import os
from unittest.mock import MagicMock, patch, ANY, AsyncMock
import asyncio


# ============================================================================
# Database URL Normalization Tests
# ============================================================================

class TestNormalizeAsyncDatabaseUrl:
    """Tests for _normalize_async_database_url function."""

    def test_normalize_postgresql_asyncpg(self):
        """Test URL already in asyncpg format."""
        from backend.services.db import _normalize_async_database_url
        
        url = "postgresql+asyncpg://user:pass@localhost/db"
        result = _normalize_async_database_url(url)
        
        assert result == url

    def test_normalize_postgresql_to_asyncpg(self):
        """Test converting postgresql:// to asyncpg format."""
        from backend.services.db import _normalize_async_database_url
        
        url = "postgresql://user:pass@localhost/db"
        result = _normalize_async_database_url(url)
        
        assert result == "postgresql+asyncpg://user:pass@localhost/db"

    def test_normalize_postgres_to_asyncpg(self):
        """Test converting postgres:// to asyncpg format."""
        from backend.services.db import _normalize_async_database_url
        
        url = "postgres://user:pass@localhost/db"
        result = _normalize_async_database_url(url)
        
        assert result == "postgresql+asyncpg://user:pass@localhost/db"

    def test_normalize_sqlite_to_aiosqlite(self):
        """Test converting sqlite:// to aiosqlite format."""
        from backend.services.db import _normalize_async_database_url
        
        url = "sqlite:///path/to/db.sqlite"
        result = _normalize_async_database_url(url)
        
        assert result == "sqlite+aiosqlite:///path/to/db.sqlite"

    def test_normalize_empty_url(self):
        """Test normalizing empty URL."""
        from backend.services.db import _normalize_async_database_url
        
        assert _normalize_async_database_url("") == ""
        assert _normalize_async_database_url(None) == ""
        assert _normalize_async_database_url("   ") == ""

    def test_normalize_unrecognized_url(self):
        """Test normalizing unrecognized URL format."""
        from backend.services.db import _normalize_async_database_url
        
        url = "mysql://user:pass@localhost/db"
        result = _normalize_async_database_url(url)
        
        assert result == url  # Returned as-is


# ============================================================================
# Postgres Configured Tests
# ============================================================================

class TestIsPostgresConfigured:
    """Tests for is_postgres_configured function."""

    def test_postgres_configured(self):
        """Test when PostgreSQL is configured."""
        from backend.services.db import is_postgres_configured
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://localhost/db"
            
            assert is_postgres_configured() is True

    def test_sqlite_configured(self):
        """Test when SQLite is configured."""
        from backend.services.db import is_postgres_configured
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "sqlite:///path/to/db.sqlite"
            
            assert is_postgres_configured() is True

    def test_no_database_configured(self):
        """Test when no database is configured."""
        from backend.services.db import is_postgres_configured
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = ""
            
            assert is_postgres_configured() is False


# ============================================================================
# Create Async Engine Tests
# ============================================================================

class TestCreateAsyncEngine:
    """Tests for _create_async_engine function."""

    def test_create_engine_postgres(self):
        """Test creating PostgreSQL engine."""
        from backend.services.db import _create_async_engine
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://user:pass@localhost/db"
            
            with patch('backend.services.db.is_postgres_configured', return_value=True):
                with patch('sqlalchemy.ext.asyncio.create_async_engine') as mock_create:
                    mock_engine = MagicMock()
                    mock_create.return_value = mock_engine
                    
                    result = _create_async_engine()
                    
                    assert result == mock_engine
                    mock_create.assert_called_once()
                    
                    # Check that URL was normalized
                    call_args = mock_create.call_args
                    assert "postgresql+asyncpg" in call_args[0][0]

    def test_create_engine_not_configured(self):
        """Test when database not configured."""
        from backend.services.db import _create_async_engine
        
        with patch('backend.services.db.is_postgres_configured', return_value=False):
            result = _create_async_engine()
            
            assert result is None

    def test_create_engine_test_mode(self):
        """Test creating engine in test mode."""
        from backend.services.db import _create_async_engine
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://localhost/db"
            
            with patch('backend.services.db.is_postgres_configured', return_value=True):
                with patch('os.environ.get', return_value="true"):  # TEST_MODE=true
                    with patch('sqlalchemy.ext.asyncio.create_async_engine') as mock_create:
                        mock_engine = MagicMock()
                        mock_create.return_value = mock_engine
                        
                        result = _create_async_engine()
                        
                        # Should use NullPool in test mode
                        call_kwargs = mock_create.call_args[1]
                        assert call_kwargs.get("poolclass") is not None

    def test_create_engine_import_error(self):
        """Test handling import error for SQLAlchemy."""
        from backend.services.db import _create_async_engine
        
        with patch('backend.services.db.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://localhost/db"
            
            with patch('backend.services.db.is_postgres_configured', return_value=True):
                with patch.dict('sys.modules', {'sqlalchemy.ext.asyncio': None}):
                    result = _create_async_engine()
                    
                    assert result is None


# ============================================================================
# Get Async Engine Tests
# ============================================================================

class TestGetAsyncEngine:
    """Tests for get_async_engine function."""

    def test_get_engine_singleton(self):
        """Test get_async_engine returns singleton."""
        from backend.services.db import get_async_engine
        
        with patch('backend.services.db._async_engine', None):
            with patch('backend.services.db._create_async_engine') as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine
                
                result1 = get_async_engine()
                result2 = get_async_engine()
                
                # Should create only once
                mock_create.assert_called_once()
                assert result1 == result2 == mock_engine

    def test_get_existing_engine(self):
        """Test get_async_engine returns existing engine."""
        from backend.services.db import get_async_engine
        
        mock_existing = MagicMock()
        
        with patch('backend.services.db._async_engine', mock_existing):
            result = get_async_engine()
            
            assert result == mock_existing


# ============================================================================
# Database Routing Manager Tests
# ============================================================================

class TestDatabaseRoutingManagerInit:
    """Tests for DatabaseRoutingManager initialization."""

    def test_initialization(self):
        """Test DatabaseRoutingManager initialization."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        with patch('backend.services.db_routing.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://localhost/db"
            mock_settings.return_value.database_replica_urls = []
            
            manager = DatabaseRoutingManager()
            
            assert manager._primary_engine is None
            assert manager._replica_engines == []
            assert manager._replica_index == 0


class TestDatabaseRoutingManagerNormalizeUrl:
    """Tests for _normalize_url method."""

    def test_normalize_postgresql_asyncpg(self):
        """Test URL already in asyncpg format."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        manager = DatabaseRoutingManager()
        
        url = "postgresql+asyncpg://user:pass@localhost/db"
        result = manager._normalize_url(url)
        
        assert result == url

    def test_normalize_postgresql_to_asyncpg(self):
        """Test converting postgresql:// to asyncpg format."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        manager = DatabaseRoutingManager()
        
        url = "postgresql://user:pass@localhost/db"
        result = manager._normalize_url(url)
        
        assert result == "postgresql+asyncpg://user:pass@localhost/db"


class TestDatabaseRoutingManagerCreateEngine:
    """Tests for _create_engine method."""

    def test_create_primary_engine(self):
        """Test creating primary engine."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        with patch('backend.services.db_routing.create_async_engine') as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine
            
            manager = DatabaseRoutingManager()
            
            url = "postgresql+asyncpg://user:pass@localhost/db"
            result = manager._create_engine(url, pool_size=15, is_primary=True)
            
            assert result == mock_engine
            
            # Check pool_size for primary
            call_kwargs = mock_create.call_args[1]
            assert call_kwargs["pool_size"] == 15
            assert call_kwargs["max_overflow"] == 5

    def test_create_replica_engine(self):
        """Test creating replica engine."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        with patch('backend.services.db_routing.create_async_engine') as mock_create:
            mock_engine = MagicMock()
            mock_create.return_value = mock_engine
            
            manager = DatabaseRoutingManager()
            
            url = "postgresql+asyncpg://user:pass@replica/db"
            result = manager._create_engine(url, pool_size=10, is_primary=False)
            
            assert result == mock_engine
            
            # Check overflow for replica (higher)
            call_kwargs = mock_create.call_args[1]
            assert call_kwargs["max_overflow"] == 10

    def test_create_engine_test_mode(self):
        """Test creating engine in test mode."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        with patch('os.environ.get', return_value="true"):  # TEST_MODE=true
            with patch('backend.services.db_routing.create_async_engine') as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine
                
                manager = DatabaseRoutingManager()
                
                url = "postgresql+asyncpg://localhost/db"
                result = manager._create_engine(url)
                
                # Should use NullPool
                call_kwargs = mock_create.call_args[1]
                assert "poolclass" in call_kwargs


class TestDatabaseRoutingManagerInitialize:
    """Tests for initialize method."""

    @pytest.mark.asyncio
    async def test_initialize_primary_only(self):
        """Test initializing with primary only."""
        from backend.services.db_routing import DatabaseRoutingManager
        
        with patch('backend.services.db_routing.get_settings') as mock_settings:
            mock_settings.return_value.database_url = "postgresql://localhost/db"
            mock_settings.return_value.database_replica_urls = []
            
            with patch.object(DatabaseRoutingManager, '_create_engine') as mock_create:
                mock_engine = MagicMock()
                mock_create.return_value = mock_engine
                
                manager = DatabaseRoutingManager()
                await manager.initialize()
                
                assert manager._primary_engine == mock_engine
                # Should create one engine for primary
                assert mock_create.call_count == 1


# ============================================================================
# Integration Tests
# ============================================================================

class TestDatabaseIntegration:
    """Integration tests for database modules."""

    def test_url_normalization_consistency(self):
        """Test that db.py and db_routing.py normalize URLs consistently."""
        from backend.services.db import _normalize_async_database_url
        from backend.services.db_routing import DatabaseRoutingManager
        
        urls = [
            "postgresql://localhost/db",
            "postgres://localhost/db",
            "postgresql+asyncpg://localhost/db",
            "sqlite:///path/to/db.sqlite"
        ]
        
        manager = DatabaseRoutingManager()
        
        for url in urls:
            result1 = _normalize_async_database_url(url)
            result2 = manager._normalize_url(url)
            
            # Both should produce same result
            assert result1 == result2

    def test_database_url_detection(self):
        """Test database URL detection across different formats."""
        from backend.services.db import is_postgres_configured
        
        test_cases = [
            ("postgresql://localhost/db", True),
            ("postgres://localhost/db", True),
            ("sqlite:///path/to/db.sqlite", True),
            ("mysql://localhost/db", False),
            ("", False),
            (None, False)
        ]
        
        for url, expected in test_cases:
            with patch('backend.services.db.get_settings') as mock_settings:
                mock_settings.return_value.database_url = url
                
                result = is_postgres_configured()
                assert result == expected, f"Failed for URL: {url}"
