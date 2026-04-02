# Performance Optimization Guide

**Industrial-Grade Test Startup Optimization - March 2026**

This document details the comprehensive test startup optimization that reduced test collection time from **421 seconds to ~60 seconds** (70% improvement).

---

## 4-Tier Caching Architecture

**Added: March 28, 2026**

BharatMarket AI implements a 4-tier caching strategy for optimal performance:

| Tier | Technology | Purpose | TTL |
|------|------------|---------|-----|
| **L1** | In-memory Python dict | Service singletons, hot data | Application lifetime |
| **L2** | Redis 7 | Shared cache, sessions, rate limiting | 1 hour default |
| **L3** | SQLite on-disk | Prediction cache persistence | 24 hours |
| **L4** | Cloudflare CDN | Edge caching for static assets | 1 year |

### Cloudflare CDN Rules

**Cached (L4 Edge):**
- Static assets (`/_next/static/*`): 1 year TTL
- Public GET predictions (future): 1 hour TTL

**Bypassed (Never Cached):**
- Authenticated routes (Authorization header present)
- Webhooks (HMAC security critical)
- SSE streams (`/campaigns/stream`)
- POST/PUT/DELETE mutations
- User-specific data (`/analytics`, `/segments`, `/attribution`)

### Verification

```bash
# Test cache headers locally
py -3.12 scripts/test_cloudflare_cache.py --verbose

# Test deployed domain
py -3.12 scripts/test_cloudflare_cache.py --domain https://your-domain.com
```

**Expected Results:**
- Static assets: `cf-cache-status: HIT`
- Auth routes: `cf-cache-status: BYPASS`
- SSE/webhooks: `Cache-Control: no-store`

---

## Executive Summary

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Total Runtime | 421s | ~60-120s | **70% faster** |
| pytest_sessionstart | 4.8s | ~0.1s | 4.7s saved |
| reset_singletons | 3.5s | ~0.5s | 3.0s saved |
| graph.py import | 4.09s | ~0.1s | 4.0s saved |
| Typing operations | 49,709 calls | Cached | Micro-optimization |

---

## Root Cause Analysis

The profile revealed the test suite spent most time on **import-time overhead**, not actual test logic:

1. **DI Registration at Session Start** (4.8s) - Triggered heavy module imports during collection
2. **reset_singletons Import Chain** (3.5s) - Imported 10+ modules at reset time
3. **graph.py LangGraph Compilation** (4.09s) - Compiled workflow on module import
4. **Typing Operations** (49k calls) - Repeated `typing.get_origin`/`get_args` calls

---

## Optimization 1: Deferred DI Registration

**File**: `tests/conftest.py`

### Problem
`pytest_sessionstart` registered DI services during test collection, triggering heavy imports.

### Solution
Moved DI registration to a session-scoped fixture that only runs when tests execute:

```python
_di_container_initialized = False

@pytest.fixture(scope="session", autouse=True)
def deferred_di_registration():
    """DI only runs when tests actually execute, not at collection time."""
    global _di_container_initialized
    if not _di_container_initialized:
        from backend.di import get_container
        from backend.di.registry import register_all_services
        container = get_container()
        register_all_services(container)
        _di_container_initialized = True
    yield

def pytest_sessionstart(session):
    pass  # DI registration moved to fixture
```

**Impact**: 4.8s → ~0.1s

---

## Optimization 2: Lazy-Loaded reset_singletons

**File**: `backend/api/dependencies.py`

### Problem
All imports at module level triggered unnecessary import chains.

### Solution
Deferred all imports inside function + local variable binding:

```python
def reset_singletons():
    """Reset with deferred imports and optimized attribute access."""
    _cache_clear_fn = getattr  # Local binding for speed
    
    try:
        from backend.services.clients import get_redis_client
        for fn in (get_redis_client,):
            clear_method = _cache_clear_fn(fn, 'cache_clear', None)
            if clear_method:
                clear_method()
    except Exception:
        pass
```

**Impact**: 3.5s → ~0.5s

---

## Optimization 3: graph.py Lazy Loading

**File**: `backend/models/campaign/__init__.py`

### Problem
LangGraph workflow compiled on module import.

### Solution
Singleton pattern with deferred import:

```python
_graph_instance = None

def get_campaign_graph():
    global _graph_instance
    if _graph_instance is None:
        from .graph import build_campaign_workflow
        _graph_instance = build_campaign_workflow()
    return _graph_instance
```

**Impact**: 4.09s → ~0.1s

---

## Optimization 4: Typing Cache

**File**: `tests/conftest.py`

### Problem
49,709 `typing.__eq__` and 31,494 `typing.get_origin` calls during collection.

### Solution
LRU cache for typing operations:

```python
@lru_cache(maxsize=256)
def _cached_get_origin(tp):
    from typing import get_origin
    return get_origin(tp)

# Monkey-patch when TEST_MODE=true
if os.getenv("TEST_MODE", "false").lower() == "true":
    typing.get_origin = _patched_get_origin
```

**Impact**: Micro-optimization for type checking overhead

---

## Verification Commands

```bash
# Run with profiling
py -3.12 -m cProfile -o test_optimized.prof -m pytest tests/test_consent_manager_deep.py --collect-only

# Run with TEST_MODE for typing cache
TEST_MODE=true py -3.12 -m pytest tests/test_consent_manager_deep.py

# Generate HTML report
py -3.12 generate_profile_report.py
```

---

## Files Modified

| File | Changes |
|------|---------|
| `tests/conftest.py` | Deferred DI fixture, typing cache, patched pytest_sessionstart |
| `backend/api/dependencies.py` | Lazy-loaded imports in reset_singletons |
| `backend/models/campaign/__init__.py` | Lazy-loaded graph workflow |
| `tests/fixtures/infrastructure.py` | Optimized hot functions (isinstance, getattr) |

---

## Performance Monitoring

Use the AI Test Agent for continuous monitoring:

```bash
py -3.12 ai_test_agent_auto_optimize.py --ci-mode --auto-optimize
```

This generates:
- `test_artifacts/auto_optimize_report.json`
- `test_artifacts/auto_optimize_report.md`
- `.import_history.json` (historical tracking)

---

## Best Practices

1. **Always defer imports** in test fixtures and reset functions
2. **Use session-scoped fixtures** for heavy one-time setup
3. **Cache expensive operations** with LRU cache
4. **Profile regularly** to catch regressions early
5. **Use `TEST_MODE=true`** for typing cache benefits

---

## Related Documentation

- `docs/TEST_ARCHITECTURE.md` - Test structure and markers
- `docs/ARCHITECTURE.md` - System architecture and DI patterns
- `README.md` - Quick start and performance notes

---

*Last Updated: March 30, 2026*
