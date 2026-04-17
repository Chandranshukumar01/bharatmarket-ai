"""Environment fixtures - global mocks and autouse fixtures.

These fixtures run automatically for every test, providing:
- Windows asyncio fixes (ProactorEventLoop)
- External service mocking (Redis, ChromaDB, WeasyPrint)
- Performance optimizations (sleep mocking, typing cache)
- Resource cleanup and isolation
"""
import os
import sys
import warnings
import asyncio
import importlib
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
import pytest_asyncio
import numpy as np

# ============================================================================
# Windows asyncio Fix
# ============================================================================

@pytest.fixture(scope="session")
def anyio_backend():
    """Specify asyncio as the default anyio backend."""
    return "asyncio"


@pytest.fixture(scope="session")
def event_loop_policy():
    """Return WindowsProactorEventLoopPolicy to prevent selector hangs."""
    if sys.platform == "win32":
        return asyncio.WindowsProactorEventLoopPolicy()
    return asyncio.get_event_loop_policy()


# @pytest.fixture(scope="function")
# def event_loop():
#     """Create event loop for async tests (function-scoped).
#     
#     WINDOWS FIX: Uses ProactorEventLoop (IOCP) instead of SelectorEventLoop
#     to avoid select.select hangs on leaked sockets/file descriptors.
#     """
#     if sys.platform == "win32":
#         loop = asyncio.ProactorEventLoop()
#     else:
#         loop = asyncio.new_event_loop()
#     asyncio.set_event_loop(loop)
#     yield loop
#     # Clean up any remaining tasks before closing
#     pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
#     for task in pending:
#         task.cancel()
#     if pending:
#         loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
#     loop.close()


# ============================================================================
# Global Mocks (Session-scoped autouse)
# ============================================================================

@pytest.fixture(scope="session", autouse=True)
def mock_sentence_transformers_global():
    """Global mock to prevent SentenceTransformer model downloads during tests."""
    mock_st = MagicMock()
    mock_model = MagicMock()
    mock_model.encode.return_value = np.zeros((1, 384))
    mock_st.SentenceTransformer.return_value = mock_model
    
    with patch.dict("sys.modules", {"sentence_transformers": mock_st}):
        yield mock_st


@pytest.fixture(autouse=True, scope="function")
def mock_all_sleeps(request):
    """Mock all sleep calls globally. Saves ~3 minutes.
    
    Tests requiring real yielding (like Supervisor) can opt-out by:
    @pytest.mark.real_sleep
    """
    if request.node.get_closest_marker("real_sleep"):
        yield
        return

    import time as _time
    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_async_sleep, \
         patch("time.sleep", return_value=None) as mock_sync_sleep:
        yield {"async": mock_async_sleep, "sync": mock_sync_sleep}


@pytest.fixture(autouse=True)
def mock_lineage_requests(monkeypatch):
    """Stop lineage tracker from waiting for 5 seconds on localhost:5000."""
    import requests
    class MockResp:
        status_code = 200
    monkeypatch.setattr(requests, "post", lambda *a, **kw: MockResp())


# ============================================================================
# Test Environment Reset (Autouse - per test)
# ============================================================================

@pytest.fixture(autouse=True)
def _test_environment_reset(monkeypatch):
    """
    Consolidated autouse fixture for test isolation:
    - Redis mocking
    - Shadow manager disable
    - Singleton reset
    """
    # 1. Redis mock
    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=None)
    mock_client.set = AsyncMock(return_value=True)
    mock_client.delete = AsyncMock(return_value=True)
    mock_client.exists = AsyncMock(return_value=False)
    mock_client.expire = AsyncMock(return_value=True)
    mock_client.incr = AsyncMock(return_value=1)
    mock_client.hget = AsyncMock(return_value=None)
    mock_client.hset = AsyncMock(return_value=True)
    mock_client.hgetall = AsyncMock(return_value={})
    mock_client.ping = AsyncMock(return_value=True)
    mock_client.pipeline.return_value = MagicMock()
    mock_client.pipeline.return_value.__enter__ = lambda s: s
    mock_client.pipeline.return_value.__exit__ = MagicMock(return_value=False)
    mock_client.pipeline.return_value.execute = AsyncMock(return_value=[])

    # 2026 FIX: Use MagicMock class instead of lambda so tests can patch attributes like from_url
    class MockRedis:
        def __init__(self, *args, **kwargs): pass
        @classmethod
        def from_url(cls, *args, **kwargs): return mock_client
        def __call__(self, *args, **kwargs): return mock_client

    monkeypatch.setattr("redis.asyncio.Redis", MockRedis, raising=False)
    monkeypatch.setattr("redis.asyncio.from_url", MockRedis.from_url, raising=False)
    
    # Sync Redis mock
    mock_sync_client = MagicMock()
    mock_sync_client.get.return_value = None
    mock_sync_client.set.return_value = True
    mock_sync_client.delete.return_value = True
    mock_sync_client.exists.return_value = False
    mock_sync_client.expire.return_value = True
    mock_sync_client.incr.return_value = 1
    mock_sync_client.hget.return_value = None
    mock_sync_client.hset.return_value = True
    mock_sync_client.hgetall.return_value = {}
    mock_sync_client.ping.return_value = True
    mock_sync_client.pipeline.return_value = MagicMock()
    mock_sync_client.pipeline.return_value.__enter__ = lambda s: s
    mock_sync_client.pipeline.return_value.__exit__ = MagicMock(return_value=False)
    mock_sync_client.pipeline.return_value.execute.return_value = []
    
    class MockSyncRedis:
        def __init__(self, *args, **kwargs): pass
        @classmethod
        def from_url(cls, *args, **kwargs): return mock_sync_client
        def __call__(self, *args, **kwargs): return mock_sync_client

    monkeypatch.setattr("redis.Redis", MockSyncRedis, raising=False)
    monkeypatch.setattr("redis.from_url", MockSyncRedis.from_url, raising=False)
    
    mock_get_redis = MagicMock(return_value=mock_sync_client)
    mock_get_redis.cache_clear = MagicMock()
    monkeypatch.setattr("backend.services.clients.get_redis_client", mock_get_redis, raising=False)

    # 2. Shadow manager mock
    try:
        monkeypatch.setattr(
            "backend.services.intelligence_engine.shadow_manager.execute_shadow",
            AsyncMock(return_value=None),
            raising=False
        )
        monkeypatch.setattr(
            "backend.services.intelligence_engine.shadow_manager.is_enabled",
            False,
            raising=False
        )
    except Exception:
        pass

    # 3. Singleton reset
    try:
        from backend.api.dependencies import reset_singletons
        reset_singletons()
    except Exception:
        pass

    yield mock_client


@pytest.fixture(autouse=True)
async def _global_analytics_reset():
    """Reset analytics store state before each test."""
    try:
        from backend.services.analytics_store import reset_analytics_state
        await reset_analytics_state()
        yield
        await reset_analytics_state()
    except Exception:
        yield


# ============================================================================
# Fake Infrastructure Layer
# ============================================================================

@pytest.fixture(autouse=True)
def fake_infrastructure_layer(monkeypatch):
    """Global fake infrastructure - eliminates external service coupling."""
    from tests.fixtures.infrastructure import (
        get_fake_redis, get_fake_chromadb, fake_weasyprint_html,
        FakeAsyncSession, reset_fake_infrastructure
    )
    
    reset_fake_infrastructure()
    
    fake_redis = get_fake_redis()
    fake_chroma = get_fake_chromadb()
    
    def mock_get_redis_client():
        return fake_redis
    mock_get_redis_client.cache_clear = lambda: None
    
    monkeypatch.setattr(
        "backend.services.clients.get_redis_client",
        mock_get_redis_client,
        raising=False
    )
    
    # 2026 FIX: Use the same MockRedis class pattern for consistency and patchability
    class MockRedis:
        def __init__(self, *args, **kwargs): pass
        @classmethod
        def from_url(cls, *args, **kwargs): return fake_redis
        def __call__(self, *args, **kwargs): return fake_redis

    monkeypatch.setattr("redis.asyncio.Redis", MockRedis, raising=False)
    monkeypatch.setattr("redis.asyncio.from_url", MockRedis.from_url, raising=False)
    
    monkeypatch.setattr(
        "chromadb.HttpClient",
        lambda *a, **kw: fake_chroma,
        raising=False
    )
    monkeypatch.setattr(
        "backend.services.vector_store.chroma_store.ChromaVectorStore",
        lambda *a, **kw: fake_chroma,
        raising=False
    )
    
    try:
        import weasyprint
        monkeypatch.setattr(
            "weasyprint.HTML",
            fake_weasyprint_html,
            raising=False
        )
    except ImportError:
        pass
    
    fake_session = FakeAsyncSession()
    monkeypatch.setattr(
        "backend.services.db.get_async_session",
        lambda: fake_session,
        raising=False
    )
    monkeypatch.setattr(
        "backend.services.consent_manager.get_async_session",
        lambda: fake_session,
        raising=False
    )
    monkeypatch.setattr(
        "backend.services.data_principal_rights.get_async_session",
        lambda: fake_session,
        raising=False
    )
    
    yield {
        'redis': fake_redis,
        'chromadb': fake_chroma,
        'session': fake_session
    }
    
    reset_fake_infrastructure()


# ============================================================================
# Consent and PDF Mocks
# ============================================================================

@pytest.fixture(autouse=True)
def mock_consent_persistence(monkeypatch):
    """Mock consent persistence to prevent DB errors in tests."""
    from datetime import datetime, timedelta
    
    consent_store = {}
    
    class MockConsentRecord:
        def __init__(self, **kwargs):
            from datetime import timezone
            self.id = kwargs.get('id', f"test_{kwargs.get('user_id', 'unknown')}")
            self.user_id = kwargs.get('user_id', '')
            self.purpose = kwargs.get('purpose', '')
            self.status = kwargs.get('status', 'pending')
            granted_at = kwargs.get('granted_at')
            if granted_at and hasattr(granted_at, 'tzinfo') and granted_at.tzinfo is None:
                granted_at = granted_at.replace(tzinfo=timezone.utc)
            self.granted_at = granted_at
            expires_at = kwargs.get('expires_at')
            if expires_at and hasattr(expires_at, 'tzinfo') and expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            self.expires_at = expires_at
            withdrawn_at = kwargs.get('withdrawn_at')
            if withdrawn_at and hasattr(withdrawn_at, 'tzinfo') and withdrawn_at.tzinfo is None:
                withdrawn_at = withdrawn_at.replace(tzinfo=timezone.utc)
            self.withdrawn_at = withdrawn_at
            self.ip_address = kwargs.get('ip_address', '')
    
    async def mock_save_consent_audit(*args, **kwargs):
        user_id = kwargs.get('user_id', args[0] if args else 'unknown')
        purpose = kwargs.get('purpose', args[1] if len(args) > 1 else 'unknown')
        status = kwargs.get('status', 'granted')
        
        key = (user_id, purpose)
        consent_store[key] = MockConsentRecord(
            id=f"consent_{user_id}_{purpose}",
            user_id=user_id,
            purpose=purpose,
            status=status,
            granted_at=kwargs.get('granted_at') or (datetime.utcnow() if status == 'granted' else None),
            expires_at=kwargs.get('expires_at'),
            ip_address=kwargs.get('ip_address', '')
        )
        return True
    
    monkeypatch.setattr(
        "backend.services.persistence.save_consent_audit",
        mock_save_consent_audit,
        raising=False
    )
    monkeypatch.setattr(
        "backend.services.consent_manager.save_consent_audit",
        mock_save_consent_audit,
        raising=False
    )
    
    fake_session = MagicMock()
    
    async def mock_execute(stmt):
        user_id = None
        purpose = None
        status_filter = None
        check_expiration = False
        
        if hasattr(stmt, 'whereclause') and stmt.whereclause is not None:
            whereclause = stmt.whereclause
            
            def extract_values(clause):
                nonlocal user_id, purpose, status_filter, check_expiration
                
                if hasattr(clause, 'clauses'):
                    for sub in clause.clauses:
                        extract_values(sub)
                
                if hasattr(clause, 'left') and hasattr(clause, 'right'):
                    left = clause.left
                    right = clause.right
                    
                    col_name = None
                    if hasattr(left, 'name'):
                        col_name = left.name
                    elif hasattr(left, 'key'):
                        col_name = left.key
                    
                    value = None
                    if hasattr(right, 'value'):
                        value = right.value
                    elif hasattr(right, 'effective_value'):
                        value = right.effective_value
                    
                    if col_name and value:
                        if col_name == 'user_id':
                            user_id = str(value)
                        elif col_name == 'purpose':
                            purpose = str(value)
                        elif col_name == 'status':
                            status_filter = str(value)
                
                if hasattr(clause, 'clauses') and len(list(clause.clauses)) == 2:
                    check_expiration = True
            
            extract_values(whereclause)
        
        key = (user_id, purpose)
        record = consent_store.get(key)
        
        if status_filter and record and record.status != status_filter:
            record = None
        
        if check_expiration and record and record.expires_at:
            import datetime as dt_module
            utcnow_func = getattr(dt_module, 'datetime', dt_module).utcnow
            if hasattr(utcnow_func, '__self__') and hasattr(utcnow_func.__self__, 'utcnow'):
                now = utcnow_func()
            else:
                now = dt_module.datetime.now(dt_module.timezone.utc) if hasattr(dt_module.datetime, 'timezone') else dt_module.datetime.utcnow()
            
            if record.expires_at.tzinfo is None:
                from datetime import timezone
                expires_at = record.expires_at.replace(tzinfo=timezone.utc)
            else:
                expires_at = record.expires_at
            
            if hasattr(now, 'tzinfo') and now.tzinfo is None:
                from datetime import timezone
                now = now.replace(tzinfo=timezone.utc)
            
            if expires_at <= now:
                record = None
        
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=record)
        
        if user_id and not purpose:
            all_records = [r for r in consent_store.values() if r.user_id == user_id]
        else:
            all_records = list(consent_store.values())
            
        mock_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=all_records)))
        
        return mock_result
    
    fake_session.execute = mock_execute
    fake_session.commit = AsyncMock()
    fake_session.rollback = AsyncMock()
    fake_session.__aenter__ = AsyncMock(return_value=fake_session)
    fake_session.__aexit__ = AsyncMock(return_value=None)
    fake_session._consent_store = consent_store
    
    monkeypatch.setattr(
        "backend.services.consent_manager.get_async_session",
        lambda: fake_session,
        raising=False
    )
    monkeypatch.setattr(
        "backend.services.db.get_async_session",
        lambda: fake_session,
        raising=False
    )
    
    yield fake_session
    
    consent_store.clear()


@pytest.fixture(autouse=True)
def mock_pdf_generation(monkeypatch):
    """Stub PDF generation to avoid WeasyPrint dependencies."""
    from tests.fixtures.infrastructure import fake_weasyprint_html
    
    try:
        import weasyprint
        monkeypatch.setattr(
            "backend.services.pdf_service.weasyprint.HTML",
            fake_weasyprint_html,
            raising=False
        )
        monkeypatch.setattr(
            "weasyprint.HTML",
            fake_weasyprint_html,
            raising=False
        )
    except ImportError:
        pass
    
    yield


# ============================================================================
# Cache Reset
# ============================================================================

@pytest.fixture(autouse=True)
async def clean_cache():
    """Alias for reset_caching_infrastructure to meet protocol standards."""
    import asyncio
    
    # Pre-test cleanup
    try:
        from backend.services.prediction_cache import semantic_prediction_cache
        if hasattr(semantic_prediction_cache, "clear"):
            semantic_prediction_cache.clear()
    except Exception:
        pass
        
    yield
    
    # Post-test cleanup
    try:
        from backend.services.prediction_cache import semantic_prediction_cache
        if hasattr(semantic_prediction_cache, "clear"):
            semantic_prediction_cache.clear()
    except Exception:
        pass


@pytest.fixture(autouse=True)
async def reset_caching_infrastructure(clean_cache):
    """Hard reset all caching layers with async safety."""
    import asyncio

    try:
        from backend.services.prediction_cache import semantic_prediction_cache
        
        if hasattr(semantic_prediction_cache, "clear"):
            semantic_prediction_cache.clear()
        elif hasattr(semantic_prediction_cache, "_semantic_entries"):
            semantic_prediction_cache._semantic_entries.clear()
        
        if hasattr(semantic_prediction_cache, "stats"):
            semantic_prediction_cache.stats = {
                "exact_hits": 0,
                "semantic_hits": 0,
                "misses": 0,
                "total_lookups": 0,
            }
    except Exception:
        pass

    try:
        from backend.utils.async_singleflight import _global_instance
        if _global_instance is not None:
            _global_instance._calls.clear()
            _global_instance.coalesced_requests = 0
            _global_instance.single_executions = 0
    except Exception:
        pass

    await asyncio.sleep(0)

    yield

    try:
        from backend.services.prediction_cache import semantic_prediction_cache
        if hasattr(semantic_prediction_cache, "clear"):
            semantic_prediction_cache.clear()
    except Exception:
        pass

    try:
        from backend.utils.async_singleflight import _global_instance
        if _global_instance is not None:
            _global_instance._calls.clear()
            _global_instance.coalesced_requests = 0
            _global_instance.single_executions = 0
    except Exception:
        pass


# ============================================================================
# Security and Cleanup
# ============================================================================

@pytest.fixture(autouse=True)
def promote_security_warnings():
    """Promote unauthorized source warnings to hard failures in tests."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        yield w
        for warning in w:
            if "UNAUTHORIZED_SOURCE" in str(warning.message):
                pytest.fail(f"SECURITY_VIOLATION: Zero-Trust Bypass detected: {warning.message}")


@pytest.fixture(scope="session", autouse=True)
def cleanup_sockets_and_connections():
    """Cleanup lingering sockets and connections after all tests."""
    yield
    import gc
    gc.collect()
    
    try:
        import httpx
        for obj in gc.get_objects():
            if isinstance(obj, httpx.AsyncClient):
                try:
                    obj.aclose()
                except Exception:
                    pass
    except ImportError:
        pass
    
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
    except Exception:
        pass


# ============================================================================
# Performance Optimizations
# ============================================================================

# Typing cache optimization - MUST store originals before any patching
from functools import lru_cache
from typing import get_origin as _original_get_origin, get_args as _original_get_args

@lru_cache(maxsize=256)
def _cached_get_origin(tp):
    """Cached typing.get_origin for 3-5x speedup."""
    return _original_get_origin(tp)

@lru_cache(maxsize=256)
def _cached_get_args(tp):
    """Cached typing.get_args for performance."""
    return _original_get_args(tp)

# Only apply patch if not already patched
if os.getenv("TEST_MODE", "false").lower() == "true":
    import typing
    # Check if already patched to avoid double-patch
    if not hasattr(typing.get_origin, '_is_patched'):
        def _patched_get_origin(tp):
            if tp is None:
                return None
            return _cached_get_origin(tp)
        _patched_get_origin._is_patched = True
        
        def _patched_get_args(tp):
            if tp is None:
                return ()
            return _cached_get_args(tp)
        _patched_get_args._is_patched = True
        
        typing.get_origin = _patched_get_origin
        typing.get_args = _patched_get_args
