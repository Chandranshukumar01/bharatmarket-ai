# Backend Issues

This module tracks all core business logic and API routing problems.

## Workflow Rule for this file
- DO NOT edit fixing attempts without a reproducible script.
- NEVER jump to another module before a bug here is VERIFIED fixed via `tests/repro/`.

---

## BUG-001
**Priority**: P0 (blocking load stability)
**Module**: `utils/async_singleflight.py`
**Symptom**: `assert 2 == 1` failure during industrial load testing, followed by deduplication failures in CI test suite.
**Root Cause**: Suspected race condition in distributed coalescing locks or waiter handoff logic causing multiple executors for the same concurrent key.
**Confidence**: 70%
**Status**: FIXED
**Resolution**: Hardened with generation-aware coalescing, a 5ms grace window, and anyio-based monotonic timing. Verified with 100% pass in `tests/test_coverage_definitive.py` and `tests/repro_env.py`.

## BUG-002
**Priority**: P1 (major testing debt)
**Module**: `tests/test_coverage_definitive.py`
**Symptom**: Test suite failures regarding deduplication.
**Root Cause**: Tied directly to BUG-001 logic flaw.
**Confidence**: 95%
**Status**: FIXED
**Resolution**: Resolved alongside BUG-001. All deduplication tests in the definitive suite now pass (13/13).
