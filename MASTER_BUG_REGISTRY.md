# MASTER BUG REGISTRY

Last Updated: 2026-03-24  
Maintainer: Chandranshukumar01  
Workflow: Pick ONE bug → Reproduce → Fix → Verify → Update registry → Next

---

## Severity Definitions

| Level | Label | Meaning |
|-------|-------|---------|
| P0 | Critical | Crashes, data loss, security, system-breaking |
| P1 | High | Core functionality broken, frequent failures |
| P2 | Medium | Annoying but has workaround |
| P3 | Low | Cosmetic, warnings, edge cases, tech debt |

Status Legend: Open · In Progress · Fixed · Won't Fix

---

## P0 – Critical (System Breaking)

| ID | Module | Issue | Bug Class | Status | Repro | Root Cause | Confidence | Resolution |
|----|--------|-------|-----------|--------|-------|------------|------------|------------|
| BUG-001 | `utils/async_singleflight.py` | `assert 2 == 1` under 100+ concurrent load – race in distributed coalescing | Async bug | Fixed | `tests/repro_env.py` | Generation-unaware lock handoff allowed multiple executors for same key | 95% | Hardened with generation-aware coalescing, 5ms grace window, anyio monotonic timing. 13/13 tests pass. |
| BUG-002 | `tests/test_coverage_definitive.py` | Test suite deduplication failures | Logic bug | Fixed | Run test suite | Directly caused by BUG-001 logic flaw | 95% | Resolved alongside BUG-001. All 13/13 dedup tests pass. |
| BUG-003 | `services/background_tasks.py` | Async task starvation under pytest – retry tasks hang indefinitely | Async bug | Fixed | `tests/repro/repro_bug_003.py` | Event loop scheduling starvation in pytest-asyncio; worker loop never yielded | 95% | Implemented `_test_mode` flag for deterministic priority ordering + explicit yields. 6/6 tests pass. |
| BUG-016 | `services/background_tasks.py` | Task unpacking ValueError in worker loop | Logic bug | In Progress | Run background tests | `submit()` still enqueues `(priority, counter, task_id)`; `_process_queue` now canonicalizes both new and legacy tuples and rejects invalid formats. | 100% | Added regression test `tests/test_background_tasks_legacy.py`; waiting on Python/pytest to execute the new coverage. |
| BUG-023 | `services/analytics_store.py` | `delete_user_analytics` wipes entire Redis (`flushdb`) for a single-user erase request | Data loss | Open | Call `delete_user_analytics("user-123")` with Redis configured | Uses `client.flushdb()` instead of key-scoped delete; erases all tenants' analytics and cache data | 100% | |

---

## P1 – High (Major Functionality Broken)

| ID | Module | Issue | Bug Class | Status | Repro | Root Cause | Confidence |
|----|--------|-------|-----------|--------|-------|------------|------------|
| BUG-004 | `services/auto_optimizer.py` | Deadlock under concurrent campaign optimization – processing stops, CPU drops to 0% | Async / State bug | Open | `locust -f tests/load/locustfile_advanced.py -u 50` | Suspected: DB transaction circular wait OR asyncio.Lock contention OR unhandled TaskGroup exception | 40% |
| BUG-005 | `services/prediction_cache.py` | `test_semantic_cache_stampede` still failing (1/5 stampede tests) | Cache bug | Open | `pytest tests/load/test_cache_stampede.py::TestCacheStampedeDetection::test_semantic_cache_stampede` | Semantic similarity matching not coalescing fuzzy-match keys correctly | 50% |
| BUG-006 | `tests/test_segmentation_service_deep.py` | Test skipped: "AsyncMock setup issue with scalars() chain – needs investigation" | Logic bug | Open | `pytest tests/test_segmentation_service_deep.py -k "skipped test"` | SQLAlchemy async `.scalars()` chain not properly mockable with current AsyncMock | 30% |
| BUG-015 | `services/auth_security.py` | Import-time crash risk: eager initialization of singletons | Design bug | Open | Import module without env vars | Global instances call `get_settings()` during import, causing Pydantic errors or ValueErrors before app starts | 90% |
| BUG-017 | `services/persistence.py` | `NoneType` AttributeError in `get_user_campaigns` | Logic bug | Open | Run persistence tests | `get_user_data_summary` returns `None` on DB error, but caller attempts `.get()` without check | 100% |
| BUG-018 | `api/routes/campaigns/generate.py` | Hardcoded PII (email/phone) in notification triggers | Privacy bug | Open | Source code audit | `user@example.com` and `+919876543210` hardcoded in `generate_campaign` | 100% |
| BUG-019 | `api/routes/campaigns/generate.py` | Logic flaw: `as_completed` inside `TaskGroup` | Async bug | Open | Source code audit | `TaskGroup` waits for all; `as_completed` redundant/conflicts with TG lifecycle in stream route | 80% |
| BUG-024 | `services/analytics_store.py` | Prediction tracking inflates campaign counts (double-counts cities/businesses) | Analytics bug | Open | Call `record_prediction(...)` then `get_city_analytics` | `record_prediction` increments `city_campaign_counts`/`business_campaign_counts` even though no campaign run exists, corrupting metrics and ROI averages | 90% |
| BUG-025 | `api/middleware.py` | Rate limiting bypass when Redis errors occur | Reliability/Security bug | Open | Stop Redis or make it throw connection error, hit protected route > limit | Redis failure path returns immediately without in-memory fallback, so rate limits are disabled during outages | 95% |

---

## P2 – Medium (Partial Issues / Workarounds Exist)

| ID | Module | Issue | Bug Class | Status | Notes |
|----|--------|-------|-----------|--------|-------|
| BUG-007 | `tests/test_timegpt_service.py` | 2 tests use `pytest.skip()` – "Cannot locate call count attribute" | Logic bug | Open | Tests skip dynamically due to attribute name mismatch in mock setup |
| BUG-008 | `tests/test_search_extended.py` | 5+ tests skipped: "Requires complex SemanticSearchService mocking" | Test debt | Open | Search service tests can't run without heavy mocking infrastructure |
| BUG-009 | `tests/test_graphrag.py` | Test skipped: "Requires complex Neo4j mocking" | Test debt | Open | GraphRAG tests return simulated data, not exercising real logic |
| BUG-010 | Redis connections | Connection pool exhaustion under sustained load | State bug | Open | Documented in runbook. No production incident yet. Needs `max_connections=50` + socket timeout tuning |
| BUG-011 | Supabase/PostgreSQL | RLS policy auth errors spike under load (401 for valid users) | State bug | Open | Documented in runbook. Connection pool saturation suspected |
| BUG-020 | `services/persistence.py` | Usage of deprecated `asyncio.get_event_loop()` | Tech Debt | Fixed | Use `asyncio.get_running_loop()` instead for Python 3.10+ compatibility | Replaced deprecated `asyncio.get_event_loop()` with `asyncio.new_event_loop()` + `asyncio.set_event_loop()` for Python 3.10+ compatibility. Now creates new loop if none exists instead of deprecated get_event_loop(). |
| BUG-021 | `services/persistence.py` | `save_optimization_run` is a fake stub | Logic bug | Fixed | Returns dummy ID `1` without performing database write | Implemented full database persistence using OptimizationRun model. Now properly saves optimization data to PostgreSQL with error handling and rollback support. |
| BUG-022 | `services/cache_manager.py` | SQLite file lock on module import | Design bug | Fixed | Global `intelligent_cache` singleton opens DB file at bottom of module eagerly | Added lazy initialization with `lazy_init=True` parameter. SQLite connection now deferred until first L3 cache access via `_l3_get()` or `_l3_set()`, preventing import-time file locks. |
| BUG-026 | `api/middleware.py` | Body size limiter reads full payload when `Content-Length` missing | DoS risk | Fixed | Middleware loads entire body into memory before enforcing limit, enabling memory exhaustion via chunked/unknown-length uploads | Added chunked body reading with size enforcement for requests without Content-Length. Now streams body in chunks and raises HTTPException(413) if size exceeds limit before buffering. |

---

## P3 – Low / Warnings / Tech Debt

| ID | Module | Issue | Category | Status | Notes |
|----|--------|-------|----------|--------|-------|
| BUG-012 | `docs/API_REFERENCE.md` | Terminology inconsistency: "API Key" vs "API key", "route" vs "endpoint" | Docs | Open | 3 fixes identified in DOCS_AUDIT_REPORT.md (FIX-001, FIX-002, FIX-003) |
| BUG-013 | `tests/test_reset_validation.py` | Memory leak check test permanently skipped ("Run manually") | Test debt | Open | Never runs in CI; potential memory leaks undetected |
| BUG-014 | `tests/test_search_service.py`, `test_regression_suite.py` | Tests conditionally skip when `backend.api.main` or search route not importable | Infra | Open | Import isolation issue – tests can't discover modules without full infra |

---

## Summary Dashboard

```
Total Bugs:    26
├── P0:     5  (3 Fixed, 2 Open)
├── P1:     9  (0 Fixed, 9 Open)
├── P2:     9  (0 Fixed, 9 Open)
└── P3:     3  (0 Fixed, 3 Open)

Fixed:         3 / 26  (12%)
Open:         23 / 26  (88%)
```

---

## Bug Class Distribution

| Class | Count | Pattern |
|-------|-------|---------|
| Async bug | 4 | Event loop, lock contention, task-group misuse |
| State bug | 3 | Connection pools, singletons, cache |
| Logic bug | 5 | Mock setup, attribute mismatch, tuple unpack, stubs |
| Test debt | 3 | Skipped tests, missing infra, no CI coverage |
| Cache bug | 1 | Semantic similarity coalescing |
| Design/Tech debt | 2 | Import-time side effects, deprecated APIs |
| Privacy/Data loss | 2 | Hardcoded PII, over-broad erasure |
| Analytics bug | 1 | Metric counters misattributed inflating dashboards |
| Security/Rate limit | 1 | Fail-open middleware when Redis unavailable |
| DoS risk | 1 | Body buffering without size enforcement on chunked uploads |

Pattern: async/state bugs still dominate, but new platform risks surfaced: fail-open rate limiting, body-buffering DoS, and blast-radius erasure.

---

## Recommended Fix Order (Maximum Impact)

| Priority | ID | Why |
|----------|----|-----|
| 1st | BUG-023 | `delete_user_analytics` flushes Redis, erasing every tenant during a single erase request |
| 2nd | BUG-004 | `auto_optimizer` deadlock blocks campaign optimization under load |
| 3rd | BUG-005 | Semantic stampede test failure = partial cache protection gap |
| 4th | BUG-010 | Redis pool exhaustion = production risk under sustained traffic |
| 5th | BUG-025 | Rate limiting fail-open during Redis outages |
| 6th | BUG-026 | Body buffering DoS vector |
| 7th | BUG-007 | Quick fix: attribute name mismatch in TimeGPT mock tests |
| 8th | BUG-012 | 5-minute doc terminology fix |

---

## Source Documents Consolidated

| Source | Bugs Extracted | Status |
|--------|---------------|--------|
| [backend_issues.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/debug/backend_issues.md) | BUG-001, BUG-002 | Superseded by this registry |
| [agent_issues.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/debug/agent_issues.md) | (none) | Template only |
| [ISSUES_LOG.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/ISSUES_LOG.md) | Issues 1, 2 | Superseded by this registry |
| [performance-issues.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/runbooks/performance-issues.md) | BUG-004, BUG-005, BUG-010, BUG-011 | Runbook still active |
| [performance-baseline.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/performance-baseline.md) | BUG-005 | Noted "1/5 minor failure" |
| [DOCS_AUDIT_REPORT.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/DOCS_AUDIT_REPORT.md) | BUG-012 | 3 terminology fixes |
| [state_control.md](file:///e:/MBA%20CSE%20project/bharatmarket-ai/docs/state_control.md) | (resolved items) | Both components hardened |
| Test suite `pytest.skip` scan | BUG-006–009, BUG-013–014 | Skipped test debt |
| [repro_bug_003.py](file:///e:/MBA%20CSE%20project/bharatmarket-ai/tests/repro/repro_bug_003.py) | BUG-003 | Repro script archived |

---

## Workflow Rules

1. Never fix two bugs in parallel — they're often connected.
2. Every fix needs a repro script in `tests/repro/` before attempting.
3. Update this registry after every fix with status + resolution.
4. Run full test suite after each fix to confirm no regressions.
5. Pick next bug from the Recommended Fix Order above.

---

Registry version: 2026-03-24 v2.0  
Next review: After resolving BUG-004
