"""Integration test fixtures and utilities (Week 2 Day 4-5) + 2026 Chaos Testing.

Provides shared infrastructure for integration tests:
- Real database fixtures with transaction rollback
- Redis test instance fixture
- Auth fixtures for JWT testing
- Async test utilities
- Testcontainers-based chaos testing fixtures (2026)
"""

import pytest
import pytest_asyncio
import asyncio
import os
import sys
from typing import AsyncGenerator, Generator
from unittest.mock import MagicMock, AsyncMock, patch
from contextlib import asynccontextmanager
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Testcontainers imports (2026 Chaos Testing)
try:
    from testcontainers.postgres import PostgresContainer
    from testcontainers.redis import RedisContainer
    TESTCONTAINERS_AVAILABLE = True
except ImportError:
    TESTCONTAINERS_AVAILABLE = False


# =============================================================================
# Database Fixtures
# =============================================================================

@pytest.fixture(scope="function")
def event_loop():
    """Create event loop for async tests (function-scoped to prevent task accumulation).
    
    CRITICAL: Using function scope prevents pending task buildup across 2500+ tests.
    Session-scoped loops accumulate state and cause timeouts at ~79% suite progress.
    
    WINDOWS FIX: Uses ProactorEventLoop (IOCP) to avoid select.select hangs on leaked sockets.
    """
    import sys
    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()  # Windows-safe, no selector hang
    else:
        loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    # Clean up any remaining tasks before closing
    pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
    for task in pending:
        task.cancel()
    if pending:
        loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def db_engine():
    """
    Create database engine for integration tests.
    
    Uses real PostgreSQL if available, falls back to SQLite for CI.
    """
    database_url = os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///test.db")
    
    try:
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        
        engine = create_async_engine(
            database_url,
            echo=False,
            pool_size=5,
            max_overflow=10,
        )
        
        yield engine
        
        await engine.dispose()
        
    except ImportError:
        # Fallback: no real DB available
        yield None


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator:
    """
    Database session with automatic rollback.
    
    Each test gets a fresh transaction that's rolled back at the end,
    ensuring test isolation.
    """
    if db_engine is None:
        yield None
        return
    
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy.orm import sessionmaker
    
    async_session = sessionmaker(
        db_engine, 
        class_=AsyncSession, 
        expire_on_commit=False
    )
    
    async with async_session() as session:
        async with session.begin():
            yield session
            # Automatic rollback on context exit


# =============================================================================
# Redis Fixtures
# =============================================================================

@pytest_asyncio.fixture(scope="session")
async def redis_client():
    """
    Redis client for integration tests.
    
    Uses separate DB index (15) to avoid conflicts with production data.
    """
    redis_url = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
    
    try:
        import redis as redis_lib
        
        client = redis_lib.Redis.from_url(
            redis_url,
            decode_responses=True
        )
        
        # Verify connection
        client.ping()
        
        # Clear test database
        client.flushdb()
        
        yield client
        
        # Cleanup
        client.flushdb()
        client.close()
        
    except Exception as e:
        # Redis not available - yield None
        yield None


@pytest_asyncio.fixture
async def clean_redis(redis_client):
    """Redis client with guaranteed empty state for each test."""
    if redis_client:
        redis_client.flushdb()
    
    yield redis_client
    
    if redis_client:
        redis_client.flushdb()


# =============================================================================
# Auth Fixtures
# =============================================================================

@pytest.fixture
def mock_jwt_token():
    """Generate a mock JWT token for testing."""
    return "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.test.signature"


@pytest.fixture
def mock_user_id():
    """Mock user ID for testing."""
    return "test_user_12345"


@pytest.fixture
def auth_headers(mock_jwt_token):
    """HTTP headers with auth token."""
    return {
        "Authorization": f"Bearer {mock_jwt_token}",
        "Content-Type": "application/json",
    }


@pytest.fixture
def mock_auth_middleware(mock_user_id):
    """
    Mock auth middleware that bypasses real JWT validation.
    
    Returns mock user context for integration tests.
    """
    async def mock_validate_token(token):
        if not token or token == "invalid":
            raise Exception("401 Unauthorized")
        
        return {
            "user_id": mock_user_id,
            "email": "test@example.com",
            "role": "user",
        }
    
    return mock_validate_token


# =============================================================================
# Service Fixtures
# =============================================================================

@pytest.fixture
def mock_timegpt_service():
    """Mock TimeGPT service for predictable predictions."""
    async def mock_predict(*args, **kwargs):
        await asyncio.sleep(0.01)  # Minimal latency
        return {
            "prediction": {
                "expected_uplift_percent": 25.0,
                "peak_day_offset": 3,
                "confidence_interval": [20.0, 30.0],
            },
            "confidence": 0.85,
            "model": "timegpt_mock",
        }
    
    return mock_predict


@pytest.fixture
def mock_llm_service():
    """Mock LLM service for campaign generation."""
    async def mock_generate(*args, **kwargs):
        await asyncio.sleep(0.01)
        return {
            "content": {
                "whatsapp": "🪔 Diwali Sale! 🪔\nGet 20% OFF on all items!",
                "sms": "Diwali Sale! 20% OFF. Limited time!",
            },
            "cultural_score": 85.5,
            "expected_roi": 2.4,
        }
    
    return mock_generate


# =============================================================================
# Test Data Factories
# =============================================================================

@pytest.fixture
def campaign_data_factory():
    """Factory for creating test campaign data."""
    def create_campaign(overrides=None):
        data = {
            "business_name": "Test Store",
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "language": "hindi",
            "tone": "traditional",
        }
        if overrides:
            data.update(overrides)
        return data
    
    return create_campaign


@pytest.fixture
def prediction_request_factory():
    """Factory for creating test prediction requests."""
    def create_request(overrides=None):
        data = {
            "city": "jaipur",
            "festival": "diwali",
            "business_type": "retail",
            "historical_avg_daily_sales": 50000.0,
        }
        if overrides:
            data.update(overrides)
        return data
    
    return create_request


# =============================================================================
# Async Utilities
# =============================================================================

@pytest.fixture
def async_timer():
    """Utility for timing async operations."""
    import time
    
    @asynccontextmanager
    async def timer():
        start = time.time()
        elapsed = {"ms": 0}
        
        try:
            yield elapsed
        finally:
            elapsed["ms"] = (time.time() - start) * 1000
    
    return timer


@pytest.fixture
def concurrent_runner():
    """Utility for running concurrent async operations."""
    async def run_concurrent(coro_func, count: int, *args, **kwargs):
        """
        Run coro_func count times concurrently.
        
        Returns list of results in completion order.
        """
        tasks = [coro_func(*args, **kwargs) for _ in range(count)]
        return await asyncio.gather(*tasks, return_exceptions=True)
    
    return run_concurrent


@pytest.fixture
def semaphore_limited_runner():
    """Utility for running operations with concurrency limit."""
    async def run_with_limit(coro_func, items: list, max_concurrent: int = 5):
        """
        Run coro_func for each item with max_concurrent limit.
        
        Args:
            coro_func: Async function taking one item
            items: List of items to process
            max_concurrent: Maximum concurrent executions
        
        Returns:
            List of (item, result) tuples
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def run_with_sem(item):
            async with semaphore:
                result = await coro_func(item)
                return (item, result)
        
        tasks = [run_with_sem(item) for item in items]
        return await asyncio.gather(*tasks, return_exceptions=True)
    
    return run_with_limit


# =============================================================================
# Mock Utilities
# =============================================================================

@pytest.fixture
def mock_persistence_layer():
    """Comprehensive mock of persistence layer."""
    storage = {
        "campaigns": {},
        "optimizations": {},
        "predictions": {},
    }
    
    async def save_campaign(campaign_id, data):
        storage["campaigns"][campaign_id] = data
        return True
    
    async def get_campaign(campaign_id):
        return storage["campaigns"].get(campaign_id)
    
    async def save_optimization(campaign_id, data):
        storage["optimizations"][campaign_id] = data
        return True
    
    async def save_prediction(campaign_id, data):
        storage["predictions"][campaign_id] = data
        return True
    
    return {
        "storage": storage,
        "save_campaign": save_campaign,
        "get_campaign": get_campaign,
        "save_optimization": save_optimization,
        "save_prediction": save_prediction,
    }


@pytest.fixture
def mock_metrics_collector():
    """Mock metrics collector for testing."""
    metrics = {
        "counters": {},
        "timers": {},
        "gauges": {},
    }
    
    def increment(counter_name, value=1):
        metrics["counters"][counter_name] = metrics["counters"].get(counter_name, 0) + value
    
    def record_timer(timer_name, value_ms):
        if timer_name not in metrics["timers"]:
            metrics["timers"][timer_name] = []
        metrics["timers"][timer_name].append(value_ms)
    
    def set_gauge(gauge_name, value):
        metrics["gauges"][gauge_name] = value
    
    def get_stats():
        return {
            "counters": dict(metrics["counters"]),
            "timers": {
                k: {
                    "count": len(v),
                    "avg": sum(v) / len(v) if v else 0,
                    "min": min(v) if v else 0,
                    "max": max(v) if v else 0,
                }
                for k, v in metrics["timers"].items()
            },
            "gauges": dict(metrics["gauges"]),
        }
    
    return {
        "increment": increment,
        "record_timer": record_timer,
        "set_gauge": set_gauge,
        "get_stats": get_stats,
        "metrics": metrics,
    }


# =============================================================================
# Error Injection Fixtures
# =============================================================================

@pytest.fixture
def error_injector():
    """Utility for injecting errors into operations."""
    class ErrorInjector:
        def __init__(self):
            self.error_count = 0
            self.error_after = None
            self.error_type = Exception
        
        def set_error_after(self, n: int, error_type=Exception, message="Injected error"):
            """Inject error after n successful calls."""
            self.error_after = n
            self.error_type = error_type
            self.error_message = message
            self.error_count = 0
        
        async def wrap(self, coro_func):
            """Wrap coroutine to inject errors."""
            async def wrapper(*args, **kwargs):
                self.error_count += 1
                
                if self.error_after and self.error_count > self.error_after:
                    raise self.error_type(self.error_message)
                
                return await coro_func(*args, **kwargs)
            
            return wrapper
    
    return ErrorInjector()


@pytest.fixture
def latency_injector():
    """Utility for injecting latency into operations."""
    class LatencyInjector:
        def __init__(self):
            self.base_latency_ms = 0
            self.variability_ms = 0
        
        def set_latency(self, base_ms: float, variability_ms: float = 0):
            """Set latency parameters."""
            self.base_latency_ms = base_ms
            self.variability_ms = variability_ms
        
        async def wrap(self, coro_func):
            """Wrap coroutine to add latency."""
            import random
            
            async def wrapper(*args, **kwargs):
                latency = self.base_latency_ms / 1000.0
                if self.variability_ms > 0:
                    latency += random.uniform(0, self.variability_ms) / 1000.0
                
                await asyncio.sleep(latency)
                return await coro_func(*args, **kwargs)
            
            return wrapper
    
    return LatencyInjector()


# =============================================================================
# Assertion Helpers
# =============================================================================

@pytest.fixture
def assert_performance():
    """Performance assertion utilities."""
    def assert_p95(times_ms: list, threshold_ms: float, context: str = ""):
        """Assert p95 latency is below threshold."""
        if not times_ms:
            return
        
        sorted_times = sorted(times_ms)
        p95_index = int(len(sorted_times) * 0.95)
        p95 = sorted_times[p95_index]
        
        assert p95 < threshold_ms, (
            f"{context} p95 {p95:.1f}ms exceeds threshold {threshold_ms}ms"
        )
    
    def assert_no_errors(results: list, context: str = ""):
        """Assert no exceptions in results."""
        errors = [r for r in results if isinstance(r, Exception)]
        assert len(errors) == 0, f"{context} has {len(errors)} errors: {errors[:3]}"
    
    def assert_success_rate(results: list, min_rate: float, context: str = ""):
        """Assert success rate meets minimum."""
        if not results:
            return
        
        errors = [r for r in results if isinstance(r, Exception)]
        error_rate = len(errors) / len(results)
        
        assert error_rate <= (1 - min_rate), (
            f"{context} success rate {1-error_rate:.1%} below minimum {min_rate:.1%}"
        )
    
    return {
        "assert_p95": assert_p95,
        "assert_no_errors": assert_no_errors,
        "assert_success_rate": assert_success_rate,
    }


# =============================================================================
# Integration Test Decorators
# =============================================================================

def requires_database(test_func):
    """Decorator to skip test if database unavailable."""
    return pytest.mark.skipif(
        os.environ.get("TEST_DATABASE_URL") is None,
        reason="Database not available"
    )(pytest.mark.integration(test_func))


def requires_redis(test_func):
    """Decorator to skip test if Redis unavailable."""
    return pytest.mark.skipif(
        os.environ.get("TEST_REDIS_URL") is None,
        reason="Redis not available"
    )(pytest.mark.integration(test_func))


def slow_test(test_func):
    """Decorator for slow integration tests."""
    return pytest.mark.slow(
        pytest.mark.integration(test_func)
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Fixtures
    "event_loop",
    "db_engine",
    "db_session",
    "redis_client",
    "clean_redis",
    "mock_jwt_token",
    "mock_user_id",
    "auth_headers",
    "mock_auth_middleware",
    "mock_timegpt_service",
    "mock_llm_service",
    "campaign_data_factory",
    "prediction_request_factory",
    "async_timer",
    "concurrent_runner",
    "semaphore_limited_runner",
    "mock_persistence_layer",
    "mock_metrics_collector",
    "error_injector",
    "latency_injector",
    "assert_performance",
    
    # Testcontainers fixtures (2026 Chaos Testing)
    "postgres_container",
    "redis_container",
    "test_database_url",
    "test_redis_url",
    "test_redis_client",
    
    # Decorators
    "requires_database",
    "requires_redis",
    "slow_test",
]


# =============================================================================
# 2026 Testcontainers Fixtures for Chaos Testing
# =============================================================================

@pytest.fixture(scope="module")
def postgres_container() -> Generator:
    """
    PostgreSQL container for integration chaos testing.
    
    Industry 2026 Pattern:
    - Module scope: Container started once, reused across all tests in module
    - Alpine-based image: Smaller footprint, faster startup
    - Ryuk cleanup: Automatic container removal after tests
    """
    if not TESTCONTAINERS_AVAILABLE:
        pytest.skip("Testcontainers not available")
    
    postgres = PostgresContainer(
        image="postgres:15-alpine",
        username="test",
        password="test",
        dbname="bharatmarket_test",
    )
    postgres.start()
    
    yield postgres
    
    # Cleanup handled by Ryuk, but explicit stop for safety
    postgres.stop()


@pytest.fixture(scope="module")
def redis_container() -> Generator:
    """
    Redis container for integration chaos testing.
    
    Industry 2026 Pattern:
    - Module scope: Redis started once, reused across tests
    - Redis 7 Alpine: Production-matching version, minimal size
    - Dynamic port mapping: Isolated per test run
    """
    if not TESTCONTAINERS_AVAILABLE:
        pytest.skip("Testcontainers not available")
    
    # Check Docker is actually accessible (prevents hanging)
    try:
        import subprocess
        subprocess.run(["docker", "ps"], capture_output=True, timeout=5, check=True)
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
        pytest.skip("Docker not available - testcontainers requires Docker")
    
    redis = RedisContainer(image="redis:7-alpine")
    redis.start()
    
    yield redis
    
    # Cleanup
    redis.stop()


@pytest.fixture(scope="module")
def test_database_url(postgres_container) -> str:
    """Generate async PostgreSQL connection URL for tests."""
    connection_url = postgres_container.get_connection_url()
    # Convert from psycopg2 to asyncpg driver
    async_url = connection_url.replace(
        "postgresql+psycopg2", "postgresql+asyncpg"
    ).replace(
        "postgresql://", "postgresql+asyncpg://"
    )
    return async_url


@pytest.fixture(scope="module")
def test_redis_url(redis_container) -> str:
    """Generate Redis connection URL for tests."""
    host = redis_container.get_container_host_ip()
    port = redis_container.get_exposed_port(6379)
    return f"redis://{host}:{port}/0"


@pytest.fixture(scope="module")
def test_redis_client(redis_container):
    """Provide a Redis client for chaos testing."""
    import redis as redis_lib
    
    host = redis_container.get_container_host_ip()
    port = redis_container.get_exposed_port(6379)
    
    client = redis_lib.Redis(
        host=host,
        port=port,
        db=0,
        decode_responses=True
    )
    
    yield client
    
    # Cleanup: Flush all data but keep container running
    client.flushall()
