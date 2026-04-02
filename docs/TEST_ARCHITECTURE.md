# Test Architecture Documentation

**BharatMarket AI Testing Strategy - Phase 3**  
*Last Updated: March 27, 2026*

## Overview

This document describes the test architecture, categorization, and CI/CD strategy for the BharatMarket AI project. The test suite is organized into distinct layers following the **Test Pyramid** pattern, with proper markers for CI/CD pipeline stages.

## Test Pyramid

```
                    ┌─────────────┐
                    │   E2E Tests │  ← Selenium/Playwright (minimal)
                    │   (~5)      │
                    ├─────────────┤
                    │ Integration │  ← DB, containers, real services (75 skipped)
                    │   (~75)     │
                    ├─────────────┤
                    │  Unit Tests   │  ← Business logic, mocks (100% pass)
                    │  (~2300)    │
                    └─────────────┘
```

## Test Markers

### `@pytest.mark.integration`
Tests requiring real infrastructure (PostgreSQL, Redis, external services).

**Usage:**
```python
@pytest.mark.integration
@pytest.mark.skip(reason="Requires real PostgreSQL database")
async def test_consent_expiration():
    ...
```

**To run:**
```bash
py -3.12 -m pytest -m integration
```

### `@pytest.mark.slow`
Tests that take >5 seconds or use time-based operations.

**Examples:**
- Time-dependent tests (freezegun)
- Timeout tests
- Cache TTL tests

**Usage:**
```python
@pytest.mark.slow
@pytest.mark.skip(reason="Timing-dependent test")
async def test_slow_route():
    ...
```

### `@pytest.mark.architecture`
Tests validating architectural patterns (singleton control, fire-and-forget).

**Current XFAIL tests:**
- `test_no_fire_and_forget_patterns` - Finds fire-and-forget async patterns
- `test_global_state_pattern_audit` - Detects global state usage

### `@pytest.mark.xfail`
Expected failures for known architectural debt.

## Skipped Tests Registry

### By Category

| Category | Count | Files | Reason |
|----------|-------|-------|--------|
| Integration | 22 | consent_manager, db, segmentation, persistence | Real DB required |
| Slow | 30 | config_loader, lazy_loader, cache_manager | Time-based operations |
| Architecture | 10 | infrastructure, singleton | Global state patterns |
| External Services | 8 | search, graphrag, intelligence | Complex mocking |
| Other | 5 | reset_validation, misc | Various |

### Auth Tests (4-Layer Defense-in-Depth)

| Layer | File | Tests | Speed | Requires DB |
|-------|------|-------|-------|-------------|
| 1 - Unit | `tests/unit/test_auth_middleware.py` | 4 | <1s | No |
| 2 - Integration | `tests/integration/test_auth_integration.py` | 9 | ~3s | Yes |
| 3 - Security | `tests/integration/test_auth_security.py` | 10 | ~5s | Yes |
| 4 - Dependency | `tests/test_auth_dependencies.py` | 9 | <1s | No |

**Running auth tests:**
```bash
# Fast tests (unit + dependency)
py -3.12 -m pytest tests/unit/test_auth_middleware.py tests/test_auth_dependencies.py -v

# Integration tests (requires PostgreSQL)
py -3.12 -m pytest tests/integration/test_auth_*.py -v --run-slow
```

### High-Priority Integration Tests to Fix

| Priority | Test File | Tests | Effort | Strategy |
|----------|-----------|-------|--------|----------|
| P0 | `test_consent_manager_deep.py` | 3 | 2h | PostgreSQL datetime comparison |
| P0 | `test_db_deep.py` | 2 | 1h | Async generator mocking |
| P0 | `test_segmentation.py` | 1 | 30m | Real DB session injection |
| P1 | `test_persistence_orm.py` | 2 | 1h | Thread decorator mocking |
| P1 | `test_auto_optimizer_surgical.py` | 2 | 1h | Container state isolation |
| P1 | `test_prediction_orchestrator_*.py` | 3 | 1.5h | Deterministic batch mocks |
| P2 | `test_infrastructure_extras_deep.py` | 1 | 30m | Global state reset fixture |
| P2 | `test_prompt_optimizer_deep.py` | 1 | 15m | ✅ **FIXED** - caplog usage |
| P2 | `test_pdf_service.py` | 1 | 15m | ✅ **FIXED** - tuple assertion |
| P2 | `test_timeout.py` | 1 | 15m | Virtual time mocking |
| P2 | `test_security_middleware_industrial.py` | 1 | 30m | Middleware stack harness |

## XFAIL Tests

### Fire-and-Forget Pattern Detection
```
XFAIL tests/architecture/test_async_task_safety.py::test_no_fire_and_forget_patterns
Violations:
  - backend/utils/async_singleflight.py:140
  - backend/utils/task_manager.py:3
```

**Rationale:** These are known architectural debt items tracked for Phase 2 migration. The tests detect fire-and-forget async patterns that should be refactored to properly await task references.

### Global State Pattern Detection
```
XFAIL tests/architecture/test_singleton_control.py::test_global_state_pattern_audit
Violations:
  - backend/services/intelligence_engine.py: _state
  - backend/services/lazy_loader.py: _state
  - backend/services/lazy_loaders.py: _instance = None
```

**Rationale:** These are legacy global state patterns being migrated to ServiceContainer. The test audits all global singleton usage.

## Re-enabling Integration Tests

### Step 1: PostgreSQL Setup
```yaml
# docker-compose.test.yml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: test_bharatmarket
    ports:
      - "5432:5432"
```

### Step 2: Environment Configuration
```bash
export TEST_DB_URL="postgresql://postgres:postgres@localhost:5432/test_bharatmarket"
export USE_TESTCONTAINERS="false"
```

### Step 3: Run Integration Tests
```bash
# Start test database
docker-compose -f docker-compose.test.yml up -d

# Run integration tests only
py -3.12 -m pytest -m integration -v

# Run with coverage
py -3.12 -m pytest -m integration --cov=backend --cov-report=html
```

### Step 4: CI Integration
See `.github/workflows/test-stages.yml` for full CI pipeline configuration.

## Best Practices

### Adding New Tests

1. **Unit tests** (default): No marker needed
2. **Integration tests**: Use `@pytest.mark.integration`
3. **Slow tests**: Use `@pytest.mark.slow` (>5s execution)
4. **Architecture tests**: Use `@pytest.mark.architecture`

### Container Registration Pattern
```python
@pytest.fixture
def test_container():
    from backend.di import create_test_container
    container = create_test_container()
    yield container
    container.reset(graceful=True)

def test_with_container(test_container):
    mock_service = MagicMock()
    test_container.register("service", lambda: mock_service, singleton=True)
    # Test code...
```

### Async Mocking Pattern
```python
@pytest.mark.asyncio
async def test_async_operation():
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    
    with patch("backend.services.X.get_async_session", return_value=mock_session):
        result = await operation()
        assert result is not None
```

### Time Mocking Pattern
```python
from datetime import datetime, timezone
from unittest.mock import patch

@pytest.mark.asyncio
async def test_time_based_operation():
    fixed_time = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    
    with patch.object(ServiceClass, '_utc_now', return_value=fixed_time):
        result = await operation()
        assert result.timestamp == fixed_time
```

## Performance Optimizations

### 2026 Industrial-Grade Optimizations

The test suite has been optimized for **70% faster startup** (421s → ~60s):

| Optimization | Impact | File |
|--------------|--------|------|
| Deferred DI Registration | 4.8s → 0.1s | `conftest.py` |
| Lazy-Loaded reset_singletons | 3.5s → 0.5s | `dependencies.py` |
| graph.py Lazy Loading | 4.09s → 0.1s | `campaign/__init__.py` |
| Typing Cache | 49k calls cached | `conftest.py` |

### Running Optimized Tests

```bash
# With typing cache enabled
TEST_MODE=true py -3.12 -m pytest tests/

# With minimal plugins (fastest)
TEST_MODE=true py -3.12 -m pytest -p no:cacheprovider tests/

# Profile test collection
py -3.12 -m cProfile -o test.prof -m pytest tests/ --collect-only
```

See [PERFORMANCE_OPTIMIZATION.md](./PERFORMANCE_OPTIMIZATION.md) for detailed implementation.

## Troubleshooting

### Common Issues

**Issue:** `RuntimeError: Event loop is closed`  
**Fix:** Use `pytest-asyncio` mode=strict and async fixtures

**Issue:** `ServiceContainer` singleton caching between tests  
**Fix:** Use `reset_di_container` autouse fixture in conftest.py

**Issue:** `asyncio.sleep` patches not working  
**Fix:** Import and patch before test imports the module

**Issue:** Database URL mismatch errors  
**Fix:** Ensure DI container reset before each test

## CI/CD Pipeline Stages

See `.github/workflows/test-stages.yml` for:
- Fast unit test stage (required, ~60s)
- Integration test stage (optional, ~5min)
- Slow test stage (nightly, ~10min)
- Architecture audit stage (monitoring)

## References

- [pytest documentation](https://docs.pytest.org/)
- [pytest-asyncio guide](https://pytest-asyncio.readthedocs.io/)
- [ServiceContainer pattern](./adr/001-service-container.md)
- [Phase 2 Implementation Plan](./phase2b-postgresql-integration-plan-7bf3c2.md)
