# Testing Guide - BharatMarket AI

## Quick Start

### Run Integration Tests (SQLite - Fast, No Infrastructure)
```powershell
# No environment variables needed!
# SQLite in-memory database is used automatically

pytest tests/integration/ -v

# Run with strict warning enforcement (CI mode)
pytest tests/integration/ -W error

# Run with memory tracing (debug mode)
$env:PYTHONTRACEMALLOC="20"
pytest tests/integration/ -W error
```

### Run E2E Tests (Real Infrastructure - Docker Required)
```powershell
# Start infrastructure
docker-compose -f docker-compose.integration.yml up -d postgres redis neo4j

# Run E2E tests
pytest tests/e2e/ -v

# Or run all tests (E2E auto-skips if infra not available)
pytest tests/ -v
```

## Test Architecture

### Three-Layer Defense Model

| Layer | Policy | Purpose |
|-------|--------|---------|
| **Code Correctness** | `error::DeprecationWarning` | Forward compatibility |
| **Runtime Safety** | `error::ResourceWarning` | Leak detection |
| **Dependency Isolation** | `ignore:*:site-packages` | Tolerate library internals |

### Key Fixtures

- `db_session` - Database session with NullPool (prevents event loop issues)
- `async_client` - FastAPI test client with Clerk auth bypass
- `auth_headers` - Mock authentication headers
- `sample_business_data` - Business fixture for FK constraints
- `sample_customer_data` - Customer fixture with correct field names

## Warning Governance

### Our Policy

✅ **Strict on our code** - Any deprecation in our codebase fails tests  
✅ **Strict on resources** - Unclosed connections/sockets fail tests  
✅ **Tolerant of libraries** - Third-party internals are suppressed

### Configuration (`pytest.ini`)

```ini
filterwarnings =
    # Fail on our code issues
    error::DeprecationWarning
    error::PendingDeprecationWarning
    error::ResourceWarning

    # Suppress library internals only
    ignore::DeprecationWarning:httpx.*
    ignore::DeprecationWarning:anyio.*
    ignore::DeprecationWarning:sqlalchemy.*:site-packages
    ignore::DeprecationWarning:asyncpg.*
```

## Test Structure

### Integration Tests (`tests/integration/`)
- **Database**: SQLite (in-memory, async via aiosqlite)
- **Speed**: Fast (~100ms per test)
- **Isolation**: Per-test database
- **Use Case**: ORM logic, CRUD operations, business rules

### E2E Tests (`tests/e2e/`)
- **Database**: PostgreSQL (Docker)
- **Services**: Redis, Neo4j (Docker)
- **Speed**: Slower (network I/O)
- **Use Case**: External APIs, integration points, full system flow

## CI/CD Integration

### Fast CI (Unit + Integration only)
```yaml
- name: Run Fast Tests
  run: |
    pytest tests/unit/ tests/integration/ -v --tb=short -W error
```

### Full CI (With E2E)
```yaml
- name: Start Infrastructure
  run: |
    docker-compose -f docker-compose.integration.yml up -d postgres redis neo4j

- name: Run All Tests
  run: |
    pytest tests/ -v --tb=short -W error
```

## Test Categories

| Category | Count | Status |
|----------|-------|--------|
| Order Integration | 4 | ✅ Passing |
| Campaign Generation | 4 | ✅ Passing |
| Circuit Breaker | 2 | ✅ Passing |
| DB Connection | 2 | ⏭️ Skipped (needs replica) |

## Troubleshooting

### Event Loop Issues
- Already fixed via `NullPool` in `TEST_MODE`
- See `tests/integration/conftest.py`

### Database FK Errors
- Always create Business before Customer
- Use `sample_business_data` fixture

### Async Mock Issues
- Use `AsyncMock` for async functions
- See `test_campaign_generate.py` for examples

## Maintenance

### Periodic Tasks

1. **Review suppressions** - Remove `ignore::` rules after upgrading dependencies
2. **Upgrade pytest** - Remove `PytestRemovedIn8Warning` after upgrade
3. **Run debug mode** - `PYTHONTRACEMALLOC=20 pytest -W error` monthly

### Health Check

```bash
# Should always pass
pytest tests/integration/ -W error

# Should show 12 passed, 2 skipped
pytest tests/integration/ -q
```

## Files Structure

### Integration Tests (SQLite)
- `tests/integration/conftest.py` - SQLite fixtures
- `tests/integration/test_prediction_integration.py`
- `tests/integration/test_conversion_integration.py`
- `tests/integration/test_segmentation_integration.py`
- `tests/integration/test_order.py`
- `tests/integration/test_campaign_generate.py`
- `tests/integration/test_circuit_breaker_db.py`

### E2E Tests (Real Infrastructure)
- `tests/e2e/conftest.py` - Postgres/Redis/Neo4j fixtures
- `tests/e2e/test_budget_redis_integration.py`
- `tests/e2e/test_attribution_integration.py`
- `tests/e2e/test_email_integration.py`

### Architecture Tests
- `tests/architecture/test_layer_boundaries.py` - Enforces test structure

## Files Modified During Stabilization

1. `tests/integration/conftest.py` - SQLite-first architecture
2. `tests/e2e/conftest.py` - Real infrastructure support
3. `tests/e2e/test_budget_redis_integration.py` - Moved + markers
4. `tests/e2e/test_attribution_integration.py` - Moved + markers
5. `tests/e2e/test_email_integration.py` - Moved + markers
6. `tests/README.md` - Updated documentation

---

**Status**: Production-Ready ✅  
**Test Count**: ~52 Integration + ~41 E2E
**Architecture**: SQLite-first Integration, Docker-based E2E
**Warning Policy**: Strict on our code, tolerant of libraries

### Running Tests

```powershell
# Fast feedback loop (no Docker)
pytest tests/integration/ -v  # ~52 tests

# Full system tests (Docker required)
docker-compose -f docker-compose.integration.yml up -d postgres redis neo4j
pytest tests/e2e/ -v  # ~41 tests

# Architecture validation
pytest tests/architecture/ -v  # Enforces structure

# Everything
pytest tests/ -v
```
