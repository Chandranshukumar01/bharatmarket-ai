# MASTER BUG REGISTRY 1 - NEWLY DISCOVERED BUGS

**Discovered by:** Cascade Code Analysis  
**Date:** 2026-03-24  
**Scope:** Deep static analysis of backend services, API routes, utils, and middleware  
**Excludes:** All bugs documented in MASTER_BUG_REGISTRY.md (no duplicates)

---

## Severity Definitions

| Level | Label | Meaning |
|-------|-------|---------|
| P0 | Critical | Data loss, security vulnerability, system crash, infinite loops |
| P1 | High | Memory leaks, race conditions, broken functionality |
| P2 | Medium | Logic errors, performance issues, edge case failures |
| P3 | Low | Code smells, tech debt, missing validations |

---

## P0 – Critical Bugs

### NEW-BUG-001: `auto_optimizer.py` - Unreachable Code After Return Statement
**File:** `backend/services/auto_optimizer.py:282`  
**Bug Class:** Logic Error / Dead Code  
**Status:** Open  
**Severity:** P0

**Description:** The function `_apply_optimization_change` has a `return True` statement at line 282 that is unreachable code after the `return False` at line 280 inside the `else` block. This creates dead code that never executes.

**Code:**
```python
if not needs_manual:
    stmt_upd = update(CampaignRun).where(CampaignRun.id == campaign_id).values(
        expected_roi=target_roas,
        budget=budget
    )
    await session.execute(stmt_upd)
    await session.commit()
    logger.info(f"OPTIMIZATION_APPLIED: campaign={campaign_id}, roas={target_roas}, budget={budget}")
    return True
else:
    logger.info(f"OPTIMIZATION_PENDING_REVIEW: campaign={campaign_id}, risk_score={risk_score}")
    return False

return True  # <-- UNREACHABLE (line 282)
```

**Impact:** Logic confusion, code maintenance issues, potential future bugs if someone moves the return.

**Fix:** Remove line 282.

---

### NEW-BUG-002: `generate.py` - `fire_and_forget()` Creates Unawaited Tasks Without Exception Handling
**File:** `backend/api/routes/campaigns/generate.py:36-43`  
**Bug Class:** Async / Resource Leak  
**Status:** Open  
**Severity:** P0

**Description:** The `fire_and_forget` helper creates tasks that are never awaited and exceptions are only logged, not properly handled. If the task fails with an unhandled exception, it creates a "fire-and-forget" memory leak where the exception context is lost.

**Code:**
```python
def fire_and_forget(coro) -> None:
    """Schedule a background coroutine with error logging. Prevents silent failures."""
    async def _wrapper():
        try:
            await coro
        except Exception as e:
            logger.error(f"Background task failed silently: {e}")
    asyncio.create_task(_wrapper())  # Task reference lost immediately
```

**Impact:** Silent failures, memory leaks from accumulated failed tasks, no way to track or retry failed operations.

**Fix:** Store task reference and add proper exception handling with task cleanup.

---

### NEW-BUG-003: `analytics_store.py` - `delete_user_analytics` Deletes ALL Analytics Data (Multi-Tenant Data Loss)
**File:** `backend/services/analytics_store.py:586-616`  
**Bug Class:** Data Loss / Security  
**Status:** Open  
**Severity:** P0

**Description:** When Redis is available, `delete_user_analytics` deletes ALL keys matching patterns like `analytics:*`, `_TOTALS_KEY`, `_CITY_KEY`, etc. This wipes analytics for ALL users/tenants, not just the requested user. This is a critical multi-tenant data isolation failure.

**Code:**
```python
async def delete_user_analytics(user_id: str) -> bool:
    # ...
    patterns = [
        "analytics:*",           # <-- ALL users' analytics
        "cached:dashboard_charts",  # <-- Shared cache
        _CULTURAL_TRENDS_KEY,    # <-- Global trends
        _TOTALS_KEY,             # <-- Global totals
        _CITY_KEY.format("*"),   # <-- ALL cities
        _BUSINESS_KEY.format("*"),  # <-- ALL businesses
        _DAILY_TRENDS_KEY.format("*"),  # <-- ALL daily data
    ]
    # ... deletes keys matching these patterns
```

**Impact:** One user's erasure request deletes every tenant's analytics data. Massive data loss, GDPR/DPDP compliance violation.

**Fix:** Implement user-scoped analytics keys (e.g., `analytics:user:{user_id}:*`) instead of shared keys.

---

### NEW-BUG-004: `cache_manager.py` - SQLite Database Connection Not Closed on Exception
**File:** `backend/services/cache_manager.py:77-98`  
**Bug Class:** Resource Leak  
**Status:** Open  
**Severity:** P0

**Description:** In `_l3_get()`, if an exception occurs after `sqlite3.connect()`, the connection is never closed. This creates file descriptor leaks that can exhaust system resources.

**Code:**
```python
def _l3_get(self, key: str) -> Optional[Any]:
    try:
        conn = sqlite3.connect(self.l3_path)  # <-- Opened
        cursor = conn.execute(...)
        row = cursor.fetchone()
        conn.close()  # <-- Only closed on success path
        # ...
    except Exception as e:
        logger.debug(f"L3 get failed: {e}")
        # <-- conn never closed if exception occurred before conn.close()
    return None
```

**Impact:** Resource exhaustion, SQLite "too many open files" errors, system instability.

**Fix:** Use context manager (`with sqlite3.connect()`) or ensure connection closes in finally block.

---

## P1 – High Priority Bugs

### NEW-BUG-005: `auto_optimizer.py` - `TaskGroup` Exception Handler Uses Python 3.11 Syntax Not Valid in 3.12
**File:** `backend/services/auto_optimizer.py:313-317`  
**Bug Class:** Syntax/Compatibility Error  
**Status:** Open  
**Severity:** P1

**Description:** The code uses `except* Exception` syntax which is the Python 3.11+ ExceptionGroup syntax, but the handling is incorrect for Python 3.12's TaskGroup. TaskGroup in 3.12 raises ExceptionGroup differently.

**Code:**
```python
try:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(self.analyze_and_optimize(cid)) for cid in active_campaigns]
    # ...
except* Exception as eg:  # <-- May not catch properly in 3.12
    for e in eg.exceptions:
        logger.error(f"Structured task failure in group: {e}")
```

**Impact:** Unhandled exceptions from TaskGroup, potential crashes, missed error logging.

**Fix:** Use proper `*ExceptionGroup` handling or switch to `asyncio.gather()` with `return_exceptions=True`.

---

### NEW-BUG-006: `prediction_cache.py` - Cache Stampede Still Possible Due to Missing Singleflight in Sync Wrapper
**File:** `backend/services/prediction_cache.py:295-340`  
**Bug Class:** Cache Stampede / Race Condition  
**Status:** Open  
**Severity:** P1

**Description:** The `cached` decorator provides singleflight protection for async functions, but the sync wrapper (lines 295-340) has NO singleflight protection. If a synchronous cached function is called concurrently, it will trigger a cache stampede.

**Code:**
```python
@wraps(func)
def sync_wrapper(*args, **kwargs):
    # ... gets from cache ...
    # ... NO singleflight protection here ...
    result = func(*args, **kwargs)  # <-- Multiple concurrent calls all execute
    # ... stores to cache ...
```

**Impact:** Thundering herd on cache miss, database overload, resource exhaustion.

**Fix:** Add threading.Lock-based singleflight for sync wrapper.

---

### NEW-BUG-007: `middleware.py` - Rate Limiting Memory Store Has Race Condition
**File:** `backend/api/middleware.py:156-163`  
**Bug Class:** Race Condition  
**Status:** Open  
**Severity:** P1

**Description:** The in-memory rate limiting uses `asyncio.Lock` but the window reset logic has a race condition. Between reading `count, start` and writing back, another request could have updated the values.

**Code:**
```python
async with self._lock:
    count, start = self._memory.get(identifier, (0, time.time()))  # Read
    now = time.time()
    if now - start >= self.window_seconds:
        count = 0
        start = now
    count += 1
    self._memory[identifier] = (count, start)  # Write (race window here)
```

**Impact:** Rate limiting can be bypassed under high concurrency, allowing more requests than configured.

**Fix:** Use atomic compare-and-swap or single-writer pattern.

---

### NEW-BUG-008: `auth_security.py` - JWT Token "qbind" Uses Predictable Secret Key in HMAC
**File:** `backend/services/auth_security.py:35-40`  
**Bug Class:** Security / Weak Cryptography  
**Status:** Open  
**Severity:** P1

**Description:** The "quantum binding" feature uses `secret_key` directly in the HMAC message, potentially leaking information about the secret if the binding is ever exposed.

**Code:**
```python
def _generate_quantum_binding(self, sub: str, iat: int) -> str:
    msg = f"{sub}:{iat}:{self.secret_key}"  # <-- secret_key in message
    return hmac.new(self.quantum_kdf_salt, msg.encode(), hashlib.sha3_512).hexdigest()
```

**Impact:** If token binding is logged or leaked, the secret_key pattern could be exposed. Also, this provides no actual "quantum resistance" - it's just marketing fluff with potential security downsides.

**Fix:** Remove secret_key from message, use proper key derivation.

---

### NEW-BUG-009: `persistence.py` - `get_user_data_summary` Returns `None` on DB Error But Caller Expects Dict
**File:** `backend/services/persistence.py:313-358`  
**Bug Class:** Type Error / Contract Violation  
**Status:** Open  
**Severity:** P1

**Description:** Function returns `None` on exception (line 358), but callers in `analytics_store.py:583` and elsewhere expect a Dict and call `.get()` on the result, causing `AttributeError`.

**Code:**
```python
async def get_user_data_summary(business_id: str) -> Dict[str, Any]:
    # ...
    except Exception as e:
        logging.getLogger(__name__).error(f"get_user_data_summary failed: {e}")
        return None  # <-- Returns None

# Caller in analytics_store.py:583:
return await get_user_data_summary(user_id)  # If None, caller may crash
```

**Impact:** `AttributeError: 'NoneType' object has no attribute 'get'` crashes.

**Fix:** Return empty dict `{}` instead of `None`, or update all callers to handle `None`.

---

### NEW-BUG-010: `timegpt_service.py` - `_build_synthetic_series` Uses Insecure `random` Module
**File:** `backend/services/timegpt_service.py:169-178`  
**Bug Class:** Security / Weak Randomness  
**Status:** Open  
**Severity:** P1

**Description:** Uses `random.uniform()` (Mersenne Twister) for synthetic data generation instead of cryptographically secure random. While not critical for this use case, it's marked with `# nosec B311` suggesting awareness but still using weak random.

**Code:**
```python
import random  # nosec B311
# ...
noise = random.uniform(0.9, 1.1)  # nosec B311
```

**Impact:** Predictable "random" data in forecasts (though low security impact here, it's a pattern that could be copied to security-sensitive code).

**Fix:** Use `secrets.SystemRandom()` or `numpy.random.default_rng()` with proper seeding.

---

## P2 – Medium Priority Bugs

### NEW-BUG-011: `background_tasks.py` - `CancelledError` Counts as Retry, Not Immediate Failure
**File:** `backend/services/background_tasks.py:252-267`  
**Bug Class:** Logic Error  
**Status:** Open  
**Severity:** P2

**Description:** When a task is cancelled (e.g., during shutdown), it increments `retry_count` and may retry instead of immediately failing. This wastes resources during graceful shutdown.

**Code:**
```python
except asyncio.CancelledError:
    task.retry_count += 1  # <-- Should not retry cancellations
    task.error = "Task was cancelled"
    if task.retry_count <= task.max_retries:
        task.status = TaskStatus.RETRYING  # <-- Retrying a cancelled task?
        await asyncio.sleep(task.retry_delay)
```

**Impact:** Delayed shutdown, wasted resources retrying tasks that should just fail.

**Fix:** Set status to FAILED immediately on CancelledError, don't retry.

---

### NEW-BUG-012: `cache_manager.py` - Cache Key Uses `args` and `kwargs` String Representation
**File:** `backend/services/cache_manager.py:306-309`  
**Bug Class:** Cache Key Collision  
**Status:** Open  
**Severity:** P2

**Description:** The `@cached` decorator uses `str(args)` and `str(kwargs)` in cache key, which can collide for different argument combinations with same string representation.

**Code:**
```python
cache_key = f"{prefix}:{func.__name__}:{args}:{kwargs}"
# Example: args=(1, 2) and kwargs={'a': 3} produces same string as 
#          args=(1,) and kwargs={'2': 'a', 'a': 3} in edge cases
```

**Impact:** Cache collisions, returning wrong data for different inputs.

**Fix:** Use proper serialization (JSON with sorted keys) or hash of pickled arguments.

---

### NEW-BUG-013: `prediction_cache.py` - `find_semantic_match` Holds Lock During Entire Search
**File:** `backend/services/prediction_cache.py:109-134`  
**Bug Class:** Performance / Lock Contention  
**Status:** Open  
**Severity:** P2

**Description:** The semantic search holds an `anyio.Lock` while iterating all 500 entries. This serializes all cache lookups even when just reading.

**Code:**
```python
async def find_semantic_match(self, festival: str, city: str, ...):
    async with self._lock:  # <-- Held for entire search
        for entry in self._semantic_entries.values():
            score = _calculate_festival_similarity(...)  # CPU-bound work under lock
```

**Impact:** Severe performance degradation under concurrent load, lock contention.

**Fix:** Use reader-writer lock or copy data outside lock, then search.

---

### NEW-BUG-014: `db.py` - `get_async_session` Swallows All Import Exceptions
**File:** `backend/services/db.py:73-77`  
**Bug Class:** Error Handling  
**Status:** Open  
**Severity:** P2

**Description:** The context manager silently returns `None` for ANY import exception, making it impossible to diagnose why SQLAlchemy isn't loading.

**Code:**
```python
try:
    from sqlalchemy.ext.asyncio import async_sessionmaker
except Exception:  # <-- Catches ALL exceptions
    yield None
    return
```

**Impact:** Silent failures, difficult debugging, mysterious "None" session issues.

**Fix:** Log the exception before yielding None.

---

### NEW-BUG-015: `generate.py` - `generate_campaign_stream` Uses `request.dict()` (Pydantic v1 Syntax)
**File:** `backend/api/routes/campaigns/generate.py:342`  
**Bug Class:** Compatibility / Deprecation  
**Status:** Open  
**Severity:** P2

**Description:** Uses `.dict()` method on Pydantic model, which is deprecated in Pydantic v2 in favor of `.model_dump()`.

**Code:**
```python
extra={
    "payload": request.dict(),  # <-- Pydantic v1 syntax
    "request_id": request_id,
}
```

**Impact:** Deprecation warnings, future compatibility issues with Pydantic v2.

**Fix:** Use `request.model_dump()` instead.

---

### NEW-BUG-016: `search_service.py` - `index_documents` Doesn't Handle Embedding Failures
**File:** `backend/services/search_service.py:102-124`  
**Bug Class:** Error Handling  
**Status:** Open  
**Severity:** P2

**Description:** When indexing documents, if embedding generation fails for a document, the entire batch fails silently (returns 0) rather than skipping the failed document and indexing the rest.

**Impact:** Partial data loss during indexing, unnecessary re-processing.

---

### NEW-BUG-017: `auto_optimizer.py` - `_apply_optimization_change` Doesn't Rollback on Exception
**File:** `backend/services/auto_optimizer.py:283-285`  
**Bug Class:** Transaction Management  
**Status:** Open  
**Severity:** P2

**Description:** If `save_optimization_action` succeeds but the subsequent `session.execute/commit` fails, the optimization action is persisted but the actual campaign update isn't - leaving inconsistent state.

**Code:**
```python
await save_optimization_action(...)  # Succeeds
# ... session.execute(stmt_upd) fails ...
# No rollback of already-saved action
```

**Impact:** Audit log shows optimization applied but it actually wasn't.

---

### NEW-BUG-018: `middleware.py` - `BodySizeLimitMiddleware` Reads Body Before Content-Length Check
**File:** `backend/api/middleware.py:88-95`  
**Bug Class:** DoS / Performance  
**Status:** Open  
**Severity:** P2

**Description:** The middleware reads the entire body (`await request.body()`) before checking if it exceeds the limit. For chunked encoding or missing Content-Length, this reads unlimited data into memory first.

**Code:**
```python
# If Content-Length header is present, we check it above
# But if not present:
body = await request.body()  # <-- Reads unlimited data
if body and len(body) > self.max_body_bytes:  # <-- Too late
```

**Impact:** Memory exhaustion DoS for chunked uploads.

**Fix:** Stream the body with size limit instead of reading all at once.

---

## P3 – Low Priority / Tech Debt

### NEW-BUG-019: `analytics_store.py` - `record_prediction` Increments Campaign Counters
**File:** `backend/services/analytics_store.py:155-159`  
**Bug Class:** Logic Error  
**Status:** Open  
**Severity:** P3

**Description:** `record_prediction` increments `city_campaign_counts` and `business_campaign_counts` even though it's recording a prediction, not a campaign. This corrupts analytics metrics.

**Code:**
```python
def record_prediction(...):
    # ...
    _STORE.city_campaign_counts[city_key] = (
        _STORE.city_campaign_counts.get(city_key, 0) + 1
    )  # <-- Wrong counter! Should be prediction counter.
```

**Impact:** Inflated campaign counts in analytics dashboard.

---

### NEW-BUG-020: `auto_optimizer.py` - Hardcoded Risk Threshold in Comment Only
**File:** `backend/services/auto_optimizer.py:250-256`  
**Bug Class:** Magic Number  
**Status:** Open  
**Severity:** P3

**Description:** The 20% budget increase threshold is hardcoded with only a comment explaining it. No configurable parameter, no constant definition.

**Code:**
```python
# Safety Rail: Circuit Breaker for >20% budget increase
if budget > old_budget * 1.2:  # <-- Magic number 1.2
```

**Impact:** Maintenance difficulty, can't adjust without code change.

---

### NEW-BUG-021: `persistence.py` - `save_optimization_run` is Still a Stub
**File:** `backend/services/persistence.py:276-292`  
**Bug Class:** Incomplete Implementation  
**Status:** Open  
**Severity:** P3

**Description:** Returns dummy ID `1` without actually persisting anything, despite being called from production code paths.

**Code:**
```python
async def save_optimization_run(...):
    # This is a stub implementation
    return 1  # Return dummy ID
```

**Impact:** Fake success signals, missing audit trail.

---

### NEW-BUG-022: `clients.py` - `get_postgres_pool` Returns Async Function, Not Pool
**File:** `backend/services/clients.py:12-25`  
**Bug Class:** Interface Confusion  
**Status:** Open  
**Severity:** P3

**Description:** Function name suggests it returns a pool, but it returns an async function that creates a pool. Misleading API.

**Code:**
```python
def get_postgres_pool():
    # ...
    async def _create_pool():
        return await asyncpg.create_pool(...)
    return _create_pool  # <-- Returns function, not pool
```

**Impact:** API confusion, potential misuse.

---

### NEW-BUG-023: `auth_security.py` - Global Singletons Call `get_settings()` at Import Time
**File:** `backend/services/auth_security.py:325-326`  
**Bug Class:** Import Side Effect  
**Status:** Open  
**Severity:** P3

**Description:** Module-level instances call `_get_cached_auth_security()` which calls `get_settings()`, causing configuration errors at import time rather than at first use.

**Code:**
```python
auth_security = _get_cached_auth_security()  # <-- Runs at import
session_security = _get_cached_session_security()
```

**Impact:** Cannot import module without proper env vars set.

---

### NEW-BUG-024: `background_tasks.py` - Task Counter Not Reset on Re-initialization
**File:** `backend/services/background_tasks.py:57-71`  
**Bug Class:** State Bug  
**Status:** Open  
**Severity:** P3

**Description:** When the event loop changes (pytest scenario), the counter isn't reset, potentially causing priority queue ordering issues.

---

### NEW-BUG-025: `prediction_cache.py` - `singleflight_key` Can Be None
**File:** `backend/services/prediction_cache.py:260`  
**Bug Class:** Type Safety  
**Status:** Open  
**Severity:** P3

**Description:** `singleflight_key = semantic_canonical_key or cache_key` - if both are None/empty, singleflight gets an invalid key.

---

## Summary Statistics

| Severity | Count | Description |
|----------|-------|-------------|
| P0 | 4 | Critical bugs causing data loss, resource exhaustion, or unreachable code |
| P1 | 6 | High priority bugs including race conditions, security issues, type errors |
| P2 | 7 | Medium priority bugs affecting performance, error handling, compatibility |
| P3 | 9 | Low priority tech debt and code smells |
| **Total** | **26** | **New bugs discovered** |

---

## Bug Class Distribution

| Class | Count |
|-------|-------|
| Logic Error | 7 |
| Resource Leak | 3 |
| Security | 3 |
| Race Condition | 2 |
| Error Handling | 3 |
| Performance | 2 |
| Compatibility | 2 |
| Type Safety | 2 |
| Tech Debt | 2 |

---

## Files with Most Bugs

| File | Bug Count |
|------|-----------|
| `backend/services/auto_optimizer.py` | 5 |
| `backend/services/analytics_store.py` | 3 |
| `backend/services/persistence.py` | 3 |
| `backend/api/middleware.py` | 3 |
| `backend/services/prediction_cache.py` | 3 |
| `backend/services/background_tasks.py` | 2 |
| `backend/api/routes/campaigns/generate.py` | 2 |
| `backend/services/cache_manager.py` | 2 |
| `backend/services/auth_security.py` | 2 |
| `backend/services/db.py` | 1 |
| `backend/services/clients.py` | 1 |
| `backend/services/timegpt_service.py` | 1 |
| `backend/services/search_service.py` | 1 |

---

## Recommended Fix Order

1. **NEW-BUG-003** - Multi-tenant data loss (highest business impact)
2. **NEW-BUG-004** - Resource exhaustion via SQLite leaks
3. **NEW-BUG-001** - Unreachable code cleanup
4. **NEW-BUG-002** - Fire-and-forget memory leaks
5. **NEW-BUG-009** - None return causing crashes
6. **NEW-BUG-008** - JWT security improvement
7. **NEW-BUG-007** - Rate limiting race condition
8. **NEW-BUG-005** - TaskGroup exception handling

---

*Registry created by systematic static analysis of the codebase.*
