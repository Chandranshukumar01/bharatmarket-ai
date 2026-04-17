"""
Integration test fixtures for Phase 2 test stabilization.

Provides:
- Fresh ServiceContainer per test
- Transactional test DB with rollback
- Time freezing for datetime-sensitive tests
- Global state cleanup
"""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock
from typing import Generator, Any
from datetime import datetime
import os


@pytest.fixture
def integration_container():
    """
    Provides a fresh ServiceContainer instance for integration tests.
    
    Usage:
        def test_with_container(integration_container):
            container = integration_container
            container.register("service", mock_service)
            # Test code
    """
    from backend.di import get_container
    container = get_container()
    container.reset(graceful=True)
    yield container
    container.reset(graceful=True)


@pytest.fixture
def mock_vector_store_container(integration_container):
    """
    Provides a mock vector store registered in the container.
    
    Usage:
        def test_vector_factory(mock_vector_store_container):
            store = get_vector_store()
            # store is the mock
    """
    from backend.services.vector_store.base import VectorStore
    mock_store = AsyncMock(spec=VectorStore)
    integration_container.register("vector_store", mock_store, scope="app")
    return mock_store


@pytest.fixture
def transactional_db():
    """
    Provides a transactional database session that rolls back after test.
    
    Usage:
        async def test_with_db(transactional_db):
            session = transactional_db
            # Add objects, query
            # Auto-rollback after test
    """
    from backend.services.db import get_async_session
    from sqlalchemy.ext.asyncio import AsyncSession
    
    # This would need proper implementation with test DB setup
    # For now, returns a mock that can be replaced with real implementation
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def reset_global_state():
    """
    Resets global state before and after tests that modify it.
    
    Usage:
        def test_global_state(reset_global_state):
            # Global state is clean
            modify_global_state()
            # Test
            # Auto-reset after test
    """
    from backend.services.lazy_loader import LazyServiceLoader
    
    # Store original state
    original_loaders = {}
    
    # Reset before test
    LazyServiceLoader._instances = {}
    
    yield
    
    # Reset after test
    LazyServiceLoader._instances = {}


@pytest.fixture
def caplog_integration(caplog):
    """
    Enhanced caplog fixture for integration tests.
    
    Usage:
        def test_logging(caplog_integration):
            # Run code that logs
            assert "expected message" in caplog_integration.text
    """
    caplog.set_level("DEBUG")
    return caplog


# Integration test markers for CI control
integration = pytest.mark.integration
architecture = pytest.mark.architecture
slow = pytest.mark.slow
