"""Shared test fixtures for API route tests.

This conftest.py provides global fixtures to avoid duplication across test files.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch


@pytest.fixture(autouse=True)
def setup_fastapi_cache():
    """Initialize FastAPICache with InMemoryBackend so @cache decorators don't error."""
    from fastapi_cache import FastAPICache
    from fastapi_cache.backends.inmemory import InMemoryBackend

    FastAPICache.init(InMemoryBackend())
    yield
    FastAPICache.reset()


@pytest.fixture(autouse=True)
def mock_backend_cache_decorator():
    """Mock backend.decorators.cache.cached to avoid lambda argument issues."""
    with patch("backend.decorators.cache.cached") as mock_cached:

        def fake_cached(key_fn=None, ttl=300):
            def decorator(func):
                return func

            return decorator

        mock_cached.side_effect = fake_cached
        yield


@pytest.fixture
def mock_settings():
    """Mock settings for tests."""
    with patch("backend.core.config.settings.get_settings") as mock_get:
        settings = MagicMock()
        settings.webhook_secret = "test_secret"
        settings.resend_signing_secret = "test_resend_secret"
        settings.app_env = "test"
        settings.enable_timegpt = False
        mock_get.return_value = settings
        yield settings


@pytest.fixture
def mock_async_session():
    """Mock async database session."""
    with patch("backend.core.db.get_async_session") as mock_get:
        session = AsyncMock()
        mock_get.return_value.__aenter__ = AsyncMock(return_value=session)
        mock_get.return_value.__aexit__ = AsyncMock(return_value=None)
        yield session
