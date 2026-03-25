"""Deep behavioral tests for Database Service.

Coverage Goal: 90%+ for db.py
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import pytest_asyncio

from backend.services.db import (
    _normalize_async_database_url,
    is_postgres_configured,
    get_async_engine,
    get_async_session,
)


# =============================================================================
# Test _normalize_async_database_url
# =============================================================================

def test_normalize_async_postgresql():
    """Test _normalize_async_database_url for postgresql:// (Lines 15-16)."""
    result = _normalize_async_database_url("postgresql://user:pass@localhost/db")
    assert result == "postgresql+asyncpg://user:pass@localhost/db"


def test_normalize_async_postgres():
    """Test _normalize_async_database_url for postgres:// (Lines 17-18)."""
    result = _normalize_async_database_url("postgres://user:pass@localhost/db")
    assert result == "postgresql+asyncpg://user:pass@localhost/db"


def test_normalize_async_already_asyncpg():
    """Test _normalize_async_database_url for already asyncpg URL (Lines 13-14)."""
    url = "postgresql+asyncpg://user:pass@localhost/db"
    result = _normalize_async_database_url(url)
    assert result == url


def test_normalize_async_sqlite():
    """Test _normalize_async_database_url for sqlite:// (Lines 19-20)."""
    result = _normalize_async_database_url("sqlite:///./test.db")
    assert result == "sqlite+aiosqlite:///./test.db"


def test_normalize_async_sqlite_already_async():
    """Test _normalize_async_database_url for already aiosqlite URL."""
    url = "sqlite+aiosqlite:///./test.db"
    result = _normalize_async_database_url(url)
    assert result == url


def test_normalize_async_empty_url():
    """Test _normalize_async_database_url for empty URL (Lines 11-12)."""
    result = _normalize_async_database_url("")
    assert result == ""


def test_normalize_async_whitespace_url():
    """Test _normalize_async_database_url strips whitespace (Lines 10)."""
    result = _normalize_async_database_url("  postgresql://localhost/db  ")
    assert result == "postgresql+asyncpg://localhost/db"


def test_normalize_async_other_url():
    """Test _normalize_async_database_url returns unchanged for other URLs (Lines 21)."""
    url = "mysql://localhost/db"
    result = _normalize_async_database_url(url)
    assert result == url


# =============================================================================
# Test is_postgres_configured
# =============================================================================

def test_is_postgres_configured_postgresql():
    """Test is_postgres_configured with postgresql URL (Lines 26-28)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://localhost/db"
        mock_get_settings.return_value = mock_settings
        
        result = is_postgres_configured()
        assert result is True


def test_is_postgres_configured_sqlite():
    """Test is_postgres_configured with sqlite URL (Lines 28)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "sqlite:///./test.db"
        mock_get_settings.return_value = mock_settings
        
        result = is_postgres_configured()
        assert result is True


def test_is_postgres_configured_not_configured():
    """Test is_postgres_configured with no URL."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = None
        mock_get_settings.return_value = mock_settings
        
        result = is_postgres_configured()
        assert result is False


def test_is_postgres_configured_other_db():
    """Test is_postgres_configured with other database."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "mysql://localhost/db"
        mock_get_settings.return_value = mock_settings
        
        result = is_postgres_configured()
        assert result is False


def test_is_postgres_configured_whitespace():
    """Test is_postgres_configured strips whitespace (Lines 27)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "  postgresql://localhost/db  "
        mock_get_settings.return_value = mock_settings
        
        result = is_postgres_configured()
        assert result is True


# =============================================================================
# Test get_async_engine
# =============================================================================

def test_get_async_engine_not_configured():
    """Test get_async_engine when not configured (Lines 33-34)."""
    with patch("backend.services.db.is_postgres_configured", return_value=False):
        result = get_async_engine()
        assert result is None


def test_get_async_engine_no_sqlalchemy():
    """Test get_async_engine when SQLAlchemy not installed (Lines 36-39)."""
    with patch("backend.services.db.is_postgres_configured", return_value=True):
        with patch("backend.services.db.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.database_url = "postgresql://localhost/db"
            mock_get_settings.return_value = mock_settings
            
            # Simulate import error
            def mock_import(name, *args, **kwargs):
                if "sqlalchemy" in name:
                    raise ImportError("No module named 'sqlalchemy'")
                return MagicMock()
            
            with patch("builtins.__import__", side_effect=mock_import):
                result = get_async_engine()
                assert result is None


@patch("sqlalchemy.ext.asyncio.create_async_engine")
@patch("backend.services.db.is_postgres_configured", return_value=True)
def test_get_async_engine_postgresql(mock_is_configured, mock_create_engine):
    """Test get_async_engine creates PostgreSQL engine (Lines 46-48, 50-56)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://user:pass@localhost/db"
        mock_get_settings.return_value = mock_settings
        
        mock_engine = MagicMock()
        mock_create_engine.return_value = mock_engine
        
        result = get_async_engine()
        
        assert result is mock_engine
        mock_create_engine.assert_called_once()
        call_args = mock_create_engine.call_args
        assert call_args[0][0] == "postgresql+asyncpg://user:pass@localhost/db"
        assert call_args[1]["pool_pre_ping"] is True
        assert call_args[1]["connect_args"]["command_timeout"] == 5


@patch("sqlalchemy.ext.asyncio.create_async_engine")
@patch("backend.services.db.is_postgres_configured", return_value=True)
def test_get_async_engine_sqlite(mock_is_configured, mock_create_engine):
    """Test get_async_engine creates SQLite engine (Lines 46, 50-56)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "sqlite:///./test.db"
        mock_get_settings.return_value = mock_settings
        
        mock_engine = MagicMock()
        mock_create_engine.return_value = mock_engine
        
        result = get_async_engine()
        
        assert result is mock_engine
        call_args = mock_create_engine.call_args
        assert "aiosqlite" in call_args[0][0]
        # SQLite should not have command_timeout
        assert "command_timeout" not in call_args[1]["connect_args"]


@patch("backend.services.db.is_postgres_configured", return_value=True)
def test_get_async_engine_empty_url(mock_is_configured):
    """Test get_async_engine with empty normalized URL (Lines 42-43)."""
    with patch("backend.services.db.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = ""
        mock_get_settings.return_value = mock_settings
        
        result = get_async_engine()
        assert result is None


# =============================================================================
# Test get_async_session
# =============================================================================

@pytest.mark.asyncio
async def test_get_async_session_no_engine():
    """Test get_async_session yields None when no engine (Lines 61-64)."""
    with patch("backend.services.db.get_async_engine", return_value=None):
        async with get_async_session() as session:
            assert session is None


@pytest.mark.asyncio
async def test_get_async_session_no_sqlalchemy():
    """Test get_async_session yields None when SQLAlchemy not installed (Lines 66-70)."""
    mock_engine = MagicMock()
    
    with patch("backend.services.db.get_async_engine", return_value=mock_engine):
        # Simulate import error
        def mock_import(name, *args, **kwargs):
            if "sqlalchemy" in name:
                raise ImportError("No module named 'sqlalchemy'")
            return MagicMock()
        
        with patch("builtins.__import__", side_effect=mock_import):
            async with get_async_session() as session:
                assert session is None


@pytest.mark.asyncio
async def test_get_async_session_success():
    """Test get_async_session yields session (Lines 72-75)."""
    mock_engine = MagicMock()
    mock_session = AsyncMock()
    
    with patch("backend.services.db.get_async_engine", return_value=mock_engine):
        with patch("sqlalchemy.ext.asyncio.async_sessionmaker") as mock_sessionmaker:
            mock_factory = MagicMock()
            mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_sessionmaker.return_value = mock_factory
            
            async with get_async_session() as session:
                assert session is mock_session
