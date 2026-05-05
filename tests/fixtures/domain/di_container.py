"""Dependency injection container fixtures.

Provides DI container management and cleanup for test isolation.
"""

import warnings

import pytest

# Deferred DI registration state
_di_container_initialized = False


@pytest.fixture(scope="session", autouse=True)
def deferred_di_registration():
    """
    Deferred DI container registration - only runs when tests actually execute.
    2026 Optimization: Moved from pytest_sessionstart to avoid collection-time overhead.
    """
    global _di_container_initialized
    if not _di_container_initialized:
        try:
            from apps.backend.di import get_container
            from apps.backend.di.registry import register_all_services

            container = get_container()
            register_all_services(container)
            _di_container_initialized = True
        except Exception as e:
            warnings.warn(f"DI registration failed: {e}")
    yield


@pytest.fixture(autouse=True)
def reset_di_container():
    """
    Reset DI container before each test to prevent singleton caching issues.

    2026 Critical Fix: When tests override DATABASE_URL, the cached async_engine
    singleton may point to the wrong database. This fixture ensures fresh state.
    """
    from apps.backend.di import get_container

    container = get_container()
    container.reset(graceful=True)
    yield
    container.reset(graceful=True)


@pytest.fixture(autouse=True)
def reset_lazy_loaders():
    """
    Reset lazy-loading wrappers before each test.

    2026 Industrial Fix: Ensures heavy modules are re-initialized for each test,
    preventing state leakage across tests.
    """
    from apps.backend.services.lazy_loaders import LazyModuleLoader

    LazyModuleLoader.reset_all()
    yield
    LazyModuleLoader.reset_all()


@pytest.fixture
def make_container():
    """Factory fixture for creating isolated containers."""
    from apps.backend.di import create_test_container
    from apps.backend.di.registry import register_all_services

    created_containers = []

    def _make(namespace: str | None = None):
        container = create_test_container(namespace)
        register_all_services(container)
        created_containers.append(container)
        return container

    yield _make

    for container in created_containers:
        container.reset(graceful=True)


@pytest.fixture
def test_container():
    """Fresh container for each test - foundation of isolation."""
    from apps.backend.di import create_test_container
    from apps.backend.di.registry import register_all_services

    container = create_test_container()
    register_all_services(container)

    yield container

    if not container.is_empty():
        keys = container.get_instantiated_keys()
        print(f"\n⚠️  Container not empty: {keys}")

    container.reset(graceful=True)
