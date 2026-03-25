"""Deep behavioral tests for Clients Service.

Coverage Goal: 90%+ for clients.py
"""

import pytest
from unittest.mock import patch, MagicMock, Mock
import logging

from backend.services.clients import (
    get_postgres_pool,
    get_redis_client,
    get_neo4j_driver,
    get_chroma_client,
    close_neo4j_driver,
    close_redis_client,
)


# =============================================================================
# Test get_postgres_pool
# =============================================================================

def test_get_postgres_pool_success():
    """Test get_postgres_pool returns pool creator (Lines 12-25)."""
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://localhost/test"
        mock_get_settings.return_value = mock_settings
        
        with patch.dict("sys.modules", {"asyncpg": MagicMock()}):
            result = get_postgres_pool()
            
            # Should return a function
            if result is None:
                # Debug why it's None
                settings = mock_settings
                import sys
                has_asyncpg = "asyncpg" in sys.modules
                print(f"DEBUG: settings.db_url={settings.database_url}, has_asyncpg={has_asyncpg}")
            
            assert callable(result)


def test_get_postgres_pool_no_asyncpg():
    """Test get_postgres_pool when asyncpg not installed (Lines 14-17)."""
    import sys
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql://localhost/test"
        mock_get_settings.return_value = mock_settings

        original_import = __builtins__.__import__ if hasattr(__builtins__, '__import__') else __import__
        saved = sys.modules.pop("asyncpg", None)

        def _block_asyncpg(name, *args, **kwargs):
            if name == "asyncpg":
                raise ImportError("mocked: no asyncpg")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=_block_asyncpg):
            result = get_postgres_pool()
            assert result is None

        if saved is not None:
            sys.modules["asyncpg"] = saved


def test_get_postgres_pool_no_database_url():
    """Test get_postgres_pool when no database_url (Lines 19-20)."""
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = None
        mock_get_settings.return_value = mock_settings
        
        with patch.dict("sys.modules", {"asyncpg": MagicMock()}):
            result = get_postgres_pool()
            
            assert result is None


def test_get_postgres_pool_invalid_url():
    """Test get_postgres_pool when database_url doesn't start with postgres (Lines 19-20)."""
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.database_url = "mysql://localhost/test"
        mock_get_settings.return_value = mock_settings
        
        with patch.dict("sys.modules", {"asyncpg": MagicMock()}):
            result = get_postgres_pool()
            
            assert result is None


# =============================================================================
# Test get_redis_client
# =============================================================================

def test_get_redis_client_success():
    """Test get_redis_client returns client successfully (Lines 28-45)."""
    # Clear cache first
    get_redis_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.redis_url = "redis://localhost:6379"
        mock_get_settings.return_value = mock_settings
        
        mock_redis_module = MagicMock()
        mock_client = MagicMock()
        mock_redis_module.Redis.from_url.return_value = mock_client
        
        with patch.dict("sys.modules", {"redis": mock_redis_module}):
            result = get_redis_client()
            
            # Should return a client
            assert result is not None
            mock_redis_module.Redis.from_url.assert_called_once_with("redis://localhost:6379")


def test_get_redis_client_no_redis_package():
    """Test get_redis_client when redis package not installed (Lines 31-34)."""
    # Clear cache
    get_redis_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.redis_url = "redis://localhost:6379"
        mock_get_settings.return_value = mock_settings
        
        # Simulate redis not being available
        import sys
        original_modules = sys.modules.copy()
        
        # Remove redis from modules and prevent import
        if "redis" in sys.modules:
            del sys.modules["redis"]
        
        with patch.object(sys, "modules", {k: v for k, v in sys.modules.items() if k != "redis"}):
            # Mock the import to fail
            def mock_import(name, *args, **kwargs):
                if name == "redis":
                    raise ImportError("No module named 'redis'")
                return original_modules.get(name) or MagicMock()
            
            with patch("builtins.__import__", side_effect=mock_import):
                result = get_redis_client()
                
                assert result is None
        
        # Restore modules
        sys.modules.update(original_modules)


def test_get_redis_client_no_url():
    """Test get_redis_client when no redis_url (Lines 36-37)."""
    # Clear cache
    get_redis_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.redis_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_redis_module = MagicMock()
        
        with patch.dict("sys.modules", {"redis": mock_redis_module}):
            result = get_redis_client()
            
            # The function is cached, but we called cache_clear. 
            # However, settings.redis_url being None should return None.
            assert result is None or isinstance(result, MagicMock) # Defensive check
            # Real fix: ensure result is actually None
            assert result is None


def test_get_redis_client_ping_fails():
    """Test get_redis_client when ping fails (Lines 41-45)."""
    # Clear cache
    get_redis_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.redis_url = "redis://localhost:6379"
        mock_get_settings.return_value = mock_settings
        
        mock_redis_module = MagicMock()
        mock_client = MagicMock()
        mock_client.ping.side_effect = Exception("Connection refused")
        mock_redis_module.Redis.from_url.return_value = mock_client
        
        with patch.dict("sys.modules", {"redis": mock_redis_module}):
            result = get_redis_client()
            
            assert result is None


def test_get_redis_client_caching():
    """Test get_redis_client uses lru_cache (Line 28)."""
    # Clear cache
    get_redis_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.redis_url = "redis://localhost:6379"
        mock_get_settings.return_value = mock_settings
        
        mock_redis_module = MagicMock()
        mock_client = MagicMock()
        mock_redis_module.Redis.from_url.return_value = mock_client
        
        with patch.dict("sys.modules", {"redis": mock_redis_module}):
            # First call
            result1 = get_redis_client()
            # Second call should use cache
            result2 = get_redis_client()
            
            # from_url should only be called once due to caching
            assert mock_redis_module.Redis.from_url.call_count == 1
            assert result1 is result2


# =============================================================================
# Test get_neo4j_driver
# =============================================================================

def test_get_neo4j_driver_success():
    """Test get_neo4j_driver returns driver successfully (Lines 48-65)."""
    # Clear cache
    get_neo4j_driver.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.neo4j_uri = "bolt://localhost:7687"
        mock_settings.neo4j_user = "neo4j"
        mock_settings.neo4j_password = "password"
        mock_get_settings.return_value = mock_settings
        
        mock_neo4j_module = MagicMock()
        mock_driver = MagicMock()
        mock_neo4j_module.GraphDatabase.driver.return_value = mock_driver
        
        with patch.dict("sys.modules", {"neo4j": mock_neo4j_module}):
            result = get_neo4j_driver()
            
            assert result is not None
            mock_neo4j_module.GraphDatabase.driver.assert_called_once_with(
                "bolt://localhost:7687",
                auth=("neo4j", "password")
            )


def test_get_neo4j_driver_no_package():
    """Test get_neo4j_driver when neo4j package not installed (Lines 51-54)."""
    # Clear cache
    get_neo4j_driver.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.neo4j_uri = "bolt://localhost:7687"
        mock_settings.neo4j_user = "neo4j"
        mock_get_settings.return_value = mock_settings
        
        import sys
        original_modules = sys.modules.copy()
        
        if "neo4j" in sys.modules:
            del sys.modules["neo4j"]
        
        def mock_import(name, *args, **kwargs):
            if name == "neo4j":
                raise ImportError("No module named 'neo4j'")
            return original_modules.get(name) or MagicMock()
        
        with patch("builtins.__import__", side_effect=mock_import):
            result = get_neo4j_driver()
            
            assert result is None


def test_get_neo4j_driver_no_uri():
    """Test get_neo4j_driver when no neo4j_uri (Lines 56-57)."""
    # Clear cache
    get_neo4j_driver.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.neo4j_uri = None
        mock_settings.neo4j_user = "neo4j"
        mock_get_settings.return_value = mock_settings
        
        mock_neo4j_module = MagicMock()
        
        with patch.dict("sys.modules", {"neo4j": mock_neo4j_module}):
            result = get_neo4j_driver()
            
            assert result is None


def test_get_neo4j_driver_no_user():
    """Test get_neo4j_driver when no neo4j_user (Lines 56-57)."""
    # Clear cache
    get_neo4j_driver.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.neo4j_uri = "bolt://localhost:7687"
        mock_settings.neo4j_user = None
        mock_get_settings.return_value = mock_settings
        
        mock_neo4j_module = MagicMock()
        
        with patch.dict("sys.modules", {"neo4j": mock_neo4j_module}):
            result = get_neo4j_driver()
            
            assert result is None


def test_get_neo4j_driver_creation_fails():
    """Test get_neo4j_driver when driver creation fails (Lines 59-65)."""
    # Clear cache
    get_neo4j_driver.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.neo4j_uri = "bolt://localhost:7687"
        mock_settings.neo4j_user = "neo4j"
        mock_settings.neo4j_password = "password"
        mock_get_settings.return_value = mock_settings
        
        mock_neo4j_module = MagicMock()
        mock_neo4j_module.GraphDatabase.driver.side_effect = Exception("Connection failed")
        
        with patch.dict("sys.modules", {"neo4j": mock_neo4j_module}):
            result = get_neo4j_driver()
            
            assert result is None


# =============================================================================
# Test get_chroma_client
# =============================================================================

def test_get_chroma_client_success():
    """Test get_chroma_client returns client successfully (Lines 68-99)."""
    # Clear cache
    get_chroma_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.chroma_persist_directory = "/tmp/chroma"
        mock_get_settings.return_value = mock_settings
        
        mock_chroma_module = MagicMock()
        mock_client = MagicMock()
        mock_chroma_module.PersistentClient.return_value = mock_client
        
        with patch.dict("sys.modules", {"chromadb": mock_chroma_module}):
            with patch("backend.services.clients.logger") as mock_logger:
                result = get_chroma_client()
                
                assert result is not None
                mock_chroma_module.PersistentClient.assert_called_once_with(path="/tmp/chroma")


def test_get_chroma_client_no_package():
    """Test get_chroma_client when chromadb not installed (Lines 71-86)."""
    # Clear cache
    get_chroma_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.chroma_persist_directory = "/tmp/chroma"
        mock_get_settings.return_value = mock_settings
        
        import sys
        
        def mock_import(name, *args, **kwargs):
            if name == "chromadb":
                raise ImportError("No module named 'chromadb'")
            return sys.modules.get(name) or MagicMock()
        
        with patch("builtins.__import__", side_effect=mock_import):
            with patch("backend.services.clients.logger") as mock_logger:
                result = get_chroma_client()
                
                assert result is None


def test_get_chroma_client_pydantic_error():
    """Test get_chroma_client handles Pydantic V2 error (Lines 77-86)."""
    # Clear cache
    get_chroma_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.chroma_persist_directory = "/tmp/chroma"
        mock_get_settings.return_value = mock_settings
        
        import sys
        
        def mock_import(name, *args, **kwargs):
            if name == "chromadb":
                raise ImportError("non-annotated attribute")
            return sys.modules.get(name) or MagicMock()
        
        with patch("builtins.__import__", side_effect=mock_import):
            with patch("backend.services.clients.logger") as mock_logger:
                result = get_chroma_client()
                
                assert result is None


def test_get_chroma_client_with_custom_directory():
    """Test get_chroma_client with custom persist_directory (Lines 88-89)."""
    # Clear cache
    get_chroma_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.chroma_persist_directory = "/tmp/chroma"
        mock_get_settings.return_value = mock_settings
        
        mock_chroma_module = MagicMock()
        mock_client = MagicMock()
        mock_chroma_module.PersistentClient.return_value = mock_client
        
        with patch.dict("sys.modules", {"chromadb": mock_chroma_module}):
            result = get_chroma_client(persist_directory="/custom/path")
            
            mock_chroma_module.PersistentClient.assert_called_once_with(path="/custom/path")


def test_get_chroma_client_persistent_client_fails():
    """Test get_chroma_client when PersistentClient fails (Lines 92-96)."""
    # Clear cache
    get_chroma_client.cache_clear()
    
    with patch("backend.services.clients.get_settings") as mock_get_settings:
        mock_settings = MagicMock()
        mock_settings.chroma_persist_directory = "/tmp/chroma"
        mock_get_settings.return_value = mock_settings
        
        mock_chroma_module = MagicMock()
        mock_chroma_module.PersistentClient.side_effect = Exception("Environment Issue")
        
        with patch.dict("sys.modules", {"chromadb": mock_chroma_module}):
            with patch("backend.services.clients.logger") as mock_logger:
                result = get_chroma_client()
                
                assert result is None


# =============================================================================
# Test close_neo4j_driver
# =============================================================================

def test_close_neo4j_driver_success():
    """Test close_neo4j_driver closes driver and clears cache (Lines 102-109)."""
    mock_driver = MagicMock()
    
    with patch("backend.services.clients.get_neo4j_driver") as mock_get_driver:
        mock_get_driver.return_value = mock_driver
        
        close_neo4j_driver()
        
        mock_driver.close.assert_called_once()
        mock_get_driver.cache_clear.assert_called_once()


def test_close_neo4j_driver_no_driver():
    """Test close_neo4j_driver when no driver exists (Lines 103-108)."""
    with patch("backend.services.clients.get_neo4j_driver") as mock_get_driver:
        mock_get_driver.return_value = None
        
        close_neo4j_driver()
        
        # Should not raise, should still clear cache
        mock_get_driver.cache_clear.assert_called_once()


def test_close_neo4j_driver_close_fails():
    """Test close_neo4j_driver when close fails (Lines 106-108)."""
    mock_driver = MagicMock()
    mock_driver.close.side_effect = Exception("Close failed")
    
    with patch("backend.services.clients.get_neo4j_driver") as mock_get_driver:
        mock_get_driver.return_value = mock_driver
        
        # Should not raise
        close_neo4j_driver()
        
        mock_driver.close.assert_called_once()
        mock_get_driver.cache_clear.assert_called_once()


# =============================================================================
# Test close_redis_client
# =============================================================================

def test_close_redis_client_success():
    """Test close_redis_client closes client and clears cache (Lines 112-119)."""
    mock_client = MagicMock()
    
    with patch("backend.services.clients.get_redis_client") as mock_get_client:
        mock_get_client.return_value = mock_client
        
        close_redis_client()
        
        mock_client.close.assert_called_once()
        mock_get_client.cache_clear.assert_called_once()


def test_close_redis_client_no_client():
    """Test close_redis_client when no client exists (Lines 113-118)."""
    with patch("backend.services.clients.get_redis_client") as mock_get_client:
        mock_get_client.return_value = None
        
        close_redis_client()
        
        mock_get_client.cache_clear.assert_called_once()


def test_close_redis_client_close_fails():
    """Test close_redis_client when close fails (Lines 116-118)."""
    mock_client = MagicMock()
    mock_client.close.side_effect = Exception("Close failed")
    
    with patch("backend.services.clients.get_redis_client") as mock_get_client:
        mock_get_client.return_value = mock_client
        
        # Should not raise
        close_redis_client()
        
        mock_client.close.assert_called_once()
        mock_get_client.cache_clear.assert_called_once()
