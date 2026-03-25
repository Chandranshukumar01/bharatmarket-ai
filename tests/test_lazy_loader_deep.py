"""Deep behavioral tests for Lazy Loader Service.

Coverage Goal: 90%+ for lazy_loader.py
"""

import pytest
import threading
from unittest.mock import patch, MagicMock
from typing import Any

from backend.services.lazy_loader import (
    LazyServiceLoader,
    _IsolatedContext,
    loader,
    _create_chroma_service,
    _create_gemini_service,
    _create_timegpt_service,
    _create_email_service,
    _create_whatsapp_service,
    register_all_services,
    get_search_service_lazy,
    get_gemini_service_lazy,
    get_timegpt_service_lazy,
    get_email_service_lazy,
    get_whatsapp_service_lazy,
    reset_all_services,
    isolated,
)


# =============================================================================
# Test LazyServiceLoader
# =============================================================================

def test_lazy_service_loader_init():
    """Test LazyServiceLoader initialization (Lines 25-30)."""
    lazy_loader = LazyServiceLoader()
    
    assert lazy_loader._services == {}
    assert lazy_loader._initialized == set()
    assert lazy_loader._factories == {}
    assert isinstance(lazy_loader._lock, type(threading.RLock()))


def test_register():
    """Test register method (Lines 32-35)."""
    lazy_loader = LazyServiceLoader()
    
    def factory():
        return "service_instance"
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        lazy_loader.register("test_service", factory)
        
        assert "test_service" in lazy_loader._factories
        assert lazy_loader._factories["test_service"] is factory
        mock_logger.debug.assert_called_once()


def test_get_not_initialized():
    """Test get initializes service on first call (Lines 37-56)."""
    lazy_loader = LazyServiceLoader()
    
    def factory():
        return "service_instance"
    
    lazy_loader.register("test_service", factory)
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        result = lazy_loader.get("test_service")
        
        assert result == "service_instance"
        assert "test_service" in lazy_loader._initialized
        assert lazy_loader._services["test_service"] == "service_instance"
        mock_logger.info.assert_called()


def test_get_already_initialized():
    """Test get returns cached service (Lines 40-56)."""
    lazy_loader = LazyServiceLoader()
    
    call_count = 0
    
    def factory():
        nonlocal call_count
        call_count += 1
        return f"instance_{call_count}"
    
    lazy_loader.register("test_service", factory)
    
    # First call
    result1 = lazy_loader.get("test_service")
    # Second call - should use cache
    result2 = lazy_loader.get("test_service")
    
    assert result1 == result2 == "instance_1"
    assert call_count == 1  # Factory only called once


def test_get_no_factory():
    """Test get when no factory registered (Lines 42-45)."""
    lazy_loader = LazyServiceLoader()
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        result = lazy_loader.get("unregistered_service")
        
        assert result is None
        mock_logger.error.assert_called_once()


def test_get_factory_exception():
    """Test get handles factory exception (Lines 47-54)."""
    lazy_loader = LazyServiceLoader()
    
    def failing_factory():
        raise Exception("Initialization failed")
    
    lazy_loader.register("failing_service", failing_factory)
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        result = lazy_loader.get("failing_service")
        
        assert result is None
        assert "failing_service" in lazy_loader._initialized
        assert lazy_loader._services["failing_service"] is None
        mock_logger.error.assert_called_once()


def test_is_available_true():
    """Test is_available returns True for available service (Lines 58-60)."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("test_service", lambda: "instance")
    lazy_loader.get("test_service")
    
    assert lazy_loader.is_available("test_service") is True


def test_is_available_false_not_initialized():
    """Test is_available returns False for uninitialized service."""
    lazy_loader = LazyServiceLoader()
    
    assert lazy_loader.is_available("uninitialized") is False


def test_is_available_false_none_value():
    """Test is_available returns False for failed initialization."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("failing", lambda: (_ for _ in ()).throw(Exception("fail")))
    lazy_loader.get("failing")
    
    assert lazy_loader.is_available("failing") is False


def test_health():
    """Test health method (Lines 62-68)."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("healthy", lambda: "instance")
    lazy_loader.register("failing", lambda: (_ for _ in ()).throw(Exception("fail")))
    
    lazy_loader.get("healthy")
    lazy_loader.get("failing")
    
    health = lazy_loader.health()
    
    assert health["healthy"] is True
    assert health["failing"] is False


def test_health_only_initialized():
    """Test health only returns initialized services."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("test", lambda: "instance")
    # Don't initialize
    
    health = lazy_loader.health()
    
    assert "test" not in health


def test_reset():
    """Test reset method (Lines 70-77)."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("test_service", lambda: "instance")
    lazy_loader.get("test_service")
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        lazy_loader.reset("test_service")
        
        assert "test_service" not in lazy_loader._initialized
        assert "test_service" not in lazy_loader._services
        mock_logger.info.assert_called_once()


def test_reset_not_initialized():
    """Test reset when service not initialized."""
    lazy_loader = LazyServiceLoader()
    
    # Should not raise
    lazy_loader.reset("nonexistent")


def test_reset_all():
    """Test reset_all method (Lines 79-87)."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("service1", lambda: "instance1")
    lazy_loader.register("service2", lambda: "instance2")
    lazy_loader.get("service1")
    lazy_loader.get("service2")
    
    with patch("backend.services.lazy_loader.logger") as mock_logger:
        lazy_loader.reset_all()
        
        assert lazy_loader._services == {}
        assert lazy_loader._initialized == set()
        # Factories should remain
        assert "service1" in lazy_loader._factories
        mock_logger.info.assert_called_once()


# =============================================================================
# Test _IsolatedContext
# =============================================================================

def test_isolated_context():
    """Test _IsolatedContext context manager (Lines 90-114)."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("test", lambda: "original")
    lazy_loader.get("test")
    
    with _IsolatedContext(lazy_loader) as isolated_loader:
        # Inside context - should be fresh
        assert isolated_loader._services == {}
        assert isolated_loader._initialized == set()
        # Factories should be preserved
        assert "test" in isolated_loader._factories
        
        # Register and get new service inside context
        isolated_loader.register("inside", lambda: "inside_value")
        result = isolated_loader.get("inside")
        assert result == "inside_value"
    
    # Outside context - should restore original state
    assert lazy_loader._services["test"] == "original"
    assert "test" in lazy_loader._initialized
    # Inside service should not exist
    assert "inside" not in lazy_loader._services


def test_isolated_context_exception():
    """Test _IsolatedContext restores state even on exception."""
    lazy_loader = LazyServiceLoader()
    
    lazy_loader.register("test", lambda: "original")
    lazy_loader.get("test")
    
    try:
        with _IsolatedContext(lazy_loader):
            # Modify inside context
            lazy_loader._services["test"] = "modified"
            raise ValueError("Test exception")
    except ValueError:
        pass
    
    # Should restore original state
    assert lazy_loader._services["test"] == "original"


# =============================================================================
# Test Service Factory Functions
# =============================================================================

@patch("backend.services.search_service.SemanticSearchService")
def test_create_chroma_service(mock_service_class):
    """Test _create_chroma_service factory (Lines 122-126)."""
    mock_instance = MagicMock()
    mock_service_class.return_value = mock_instance
    
    result = _create_chroma_service()
    
    assert result is mock_instance
    mock_service_class.assert_called_once()


@patch("backend.services.gemini_service.GeminiService")
@patch("config.settings.get_settings")
def test_create_gemini_service(mock_get_settings, mock_gemini_class):
    """Test _create_gemini_service factory (Lines 129-135)."""
    mock_settings = MagicMock()
    mock_settings.google_api_key = "test_key"
    mock_get_settings.return_value = mock_settings
    
    mock_instance = MagicMock()
    mock_gemini_class.return_value = mock_instance
    
    result = _create_gemini_service()
    
    assert result is mock_instance
    mock_gemini_class.assert_called_once_with(api_key="test_key")


@patch("backend.services.timegpt_service.TimeGPTService")
@patch("config.settings.get_settings")
def test_create_timegpt_service(mock_get_settings, mock_timegpt_class):
    """Test _create_timegpt_service factory (Lines 138-144)."""
    mock_settings = MagicMock()
    mock_settings.timegpt_api_key = "test_key"
    mock_get_settings.return_value = mock_settings
    
    mock_instance = MagicMock()
    mock_timegpt_class.return_value = mock_instance
    
    result = _create_timegpt_service()
    
    assert result is mock_instance
    mock_timegpt_class.assert_called_once_with(api_key="test_key")


@patch("backend.services.email_service.get_email_service")
def test_create_email_service(mock_get_email):
    """Test _create_email_service factory (Lines 147-151)."""
    mock_instance = MagicMock()
    mock_get_email.return_value = mock_instance
    
    result = _create_email_service()
    
    assert result is mock_instance
    mock_get_email.assert_called_once()


@patch("backend.services.whatsapp_service.get_whatsapp_service")
def test_create_whatsapp_service(mock_get_whatsapp):
    """Test _create_whatsapp_service factory (Lines 154-158)."""
    mock_instance = MagicMock()
    mock_get_whatsapp.return_value = mock_instance
    
    result = _create_whatsapp_service()
    
    assert result is mock_instance
    mock_get_whatsapp.assert_called_once()


# =============================================================================
# Test Global Loader and Functions
# =============================================================================

def test_global_loader():
    """Test global loader instance (Line 118)."""
    assert isinstance(loader, LazyServiceLoader)


def test_register_all_services():
    """Test register_all_services (Lines 162-169)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        with patch("backend.services.lazy_loader.logger") as mock_logger:
            register_all_services()
            
            assert mock_loader.register.call_count == 5
            mock_loader.register.assert_any_call("chroma", _create_chroma_service)
            mock_loader.register.assert_any_call("gemini", _create_gemini_service)
            mock_loader.register.assert_any_call("timegpt", _create_timegpt_service)
            mock_loader.register.assert_any_call("email", _create_email_service)
            mock_loader.register.assert_any_call("whatsapp", _create_whatsapp_service)
            mock_logger.info.assert_called_once()


def test_get_search_service_lazy():
    """Test get_search_service_lazy (Lines 173-175)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        mock_loader.get.return_value = "search_service"
        
        result = get_search_service_lazy()
        
        assert result == "search_service"
        mock_loader.get.assert_called_once_with("chroma")


def test_get_gemini_service_lazy():
    """Test get_gemini_service_lazy (Lines 178-180)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        mock_loader.get.return_value = "gemini_service"
        
        result = get_gemini_service_lazy()
        
        assert result == "gemini_service"
        mock_loader.get.assert_called_once_with("gemini")


def test_get_timegpt_service_lazy():
    """Test get_timegpt_service_lazy (Lines 183-185)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        mock_loader.get.return_value = "timegpt_service"
        
        result = get_timegpt_service_lazy()
        
        assert result == "timegpt_service"
        mock_loader.get.assert_called_once_with("timegpt")


def test_get_email_service_lazy():
    """Test get_email_service_lazy (Lines 188-190)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        mock_loader.get.return_value = "email_service"
        
        result = get_email_service_lazy()
        
        assert result == "email_service"
        mock_loader.get.assert_called_once_with("email")


def test_get_whatsapp_service_lazy():
    """Test get_whatsapp_service_lazy (Lines 193-195)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        mock_loader.get.return_value = "whatsapp_service"
        
        result = get_whatsapp_service_lazy()
        
        assert result == "whatsapp_service"
        mock_loader.get.assert_called_once_with("whatsapp")


def test_reset_all_services():
    """Test reset_all_services (Lines 198-203)."""
    with patch("backend.services.lazy_loader.loader") as mock_loader:
        reset_all_services()
        
        mock_loader.reset_all.assert_called_once()


def test_isolated():
    """Test isolated context manager (Lines 206-218)."""
    # Test that isolated() returns _IsolatedContext which yields the loader
    # and provides a fresh state during execution.
    with isolated() as context_loader:
        assert isinstance(context_loader, LazyServiceLoader)
        assert context_loader is loader
        assert context_loader._services == {}
        assert context_loader._initialized == set()
        
        # Verify it works
        context_loader.register("test_svc", lambda: "val")
        assert context_loader.get("test_svc") == "val"


def test_concurrent_initialization():
    """Test thread-safe initialization with concurrent access (RLock verification)."""
    import threading
    import time
    
    lazy_loader = LazyServiceLoader()
    call_count = 0
    
    def factory():
        nonlocal call_count
        time.sleep(0.01)  # Simulate slow initialization
        call_count += 1
        return f"instance_{call_count}"
    
    lazy_loader.register("concurrent_service", factory)
    
    results = []
    errors = []
    
    def worker():
        try:
            result = lazy_loader.get("concurrent_service")
            results.append(result)
        except Exception as e:
            errors.append(e)
    
    # Spawn 10 threads simultaneously
    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # Verify only one initialization happened
    assert call_count == 1, f"Factory called {call_count} times, expected 1"
    assert len(errors) == 0, f"Errors occurred: {errors}"
    assert all(r == "instance_1" for r in results), "All threads should get same instance"
