# Test Architecture - Production-Grade

## Overview

Industrial-grade test suite with strict behavioral isolation, performance budgets, and clear ownership boundaries.

## Architecture Principles

### 1. Strict Layer Separation

```
tests/
├── unit/              # ZERO DB, pure logic, heavy mocking
├── integration/       # Cross-module flows, light DB (rollback)
├── domain/            # Business rules, boundary testing
├── service/           # Service orchestration
└── e2e/               # Full workflow validation
```

### 2. Performance Budget

| Layer | Target | Actual |
|-------|--------|--------|
| Unit suite | <30s | **2.88s** ✅ |
| DB access | ZERO | ✅ |
| Network calls | ZERO | ✅ |

### 3. Single-Behavior Tests

**Rule**: One file = One behavior axis

**Before** (Monolithic):
```
test_auto_optimizer.py (1,482 lines, 10 classes)
```

**After** (Behavior-focused):
```
tests/unit/analytics/optimizer/
├── test_state_transitions.py     (State machine logic)
├── test_budget_logic.py          (Budget calculations)
├── test_failure_modes.py         (Error handling)
├── test_stability_rules.py      (Convergence rules)
└── test_prompt_variants.py      (Variant selection)
```

## Current Structure

### Unit Tests (46 tests, 2.88s)

```
tests/unit/analytics/
├── optimizer/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_state_transitions.py (7 tests)
│   ├── test_budget_logic.py      (5 tests)
│   ├── test_failure_modes.py     (4 tests)
│   ├── test_stability_rules.py   (6 tests)
│   └── test_prompt_variants.py   (6 tests)
│
└── store/
    ├── __init__.py
    ├── conftest.py
    ├── test_event_write.py       (8 tests)
    └── test_metric_compute.py     (10 tests)
```

### Integration Tests

```
tests/integration/
├── api/
│   ├── test_health_endpoints.py
│   ├── test_dependency_checks.py
│   ├── test_error_handlers.py
│   ├── test_middleware.py
│   └── test_app_structure.py
│
└── analytics/
    └── test_optimizer_full_cycle.py
```

### Domain Tests

```
tests/domain/
├── validators/
│   ├── test_gst_validation.py
│   ├── test_pan_validation.py
│   ├── test_phone_validation.py
│   ├── test_aadhaar_validation.py
│   ├── test_pincode_validation.py
│   └── test_ifsc_validation.py
│
└── segmentation/
    └── (from test_segmentation_service.py)
```

## Test Taxonomy

### Unit Test Rules
- ✅ Single behavior per test
- ✅ Zero external dependencies (DB, network, file I/O)
- ✅ <100ms per test target
- ✅ Deterministic (no randomness, no time-based flakiness)

### Integration Test Rules
- ✅ Cross-module flows only
- ✅ DB transactions rollback after test
- ✅ No persistent state changes
- ✅ External services mocked

### Domain Test Rules
- ✅ Boundary value analysis
- ✅ Equivalence partitioning
- ✅ Business rule validation
- ✅ Pure logic, no infrastructure

## Metrics

### Performance
```
pytest tests/unit/analytics/ -v
=========================
46 passed in 2.88s
```

### Coverage Impact
- **Before**: 1 file with 1,482 lines (hard to navigate)
- **After**: 7 files, ~150 lines each (focused)

### Debuggability
- **Before**: 10 classes mixed in one file
- **After**: Single behavior per file = faster isolation

## Running Tests

### Unit Only (Fast)
```bash
pytest tests/unit/ -v
```

### Integration (With DB)
```bash
pytest tests/integration/ -v
```

### By Module
```bash
pytest tests/unit/analytics/optimizer/ -v
pytest tests/unit/analytics/store/ -v
pytest tests/domain/validators/ -v
```

### CI Pipeline
```bash
# Fast unit tests first
pytest tests/unit/ -v --tb=short

# Integration if units pass
pytest tests/integration/ -v --tb=short
```

## Ownership Mapping

| Module | Test Location | Owner |
|--------|--------------|-------|
| auto_optimizer | tests/unit/analytics/optimizer/ | Analytics Team |
| analytics_store | tests/unit/analytics/store/ | Data Team |
| validators | tests/domain/validators/ | Compliance Team |
| api/main | tests/integration/api/ | Platform Team |

## Benefits

1. **Faster CI**: 2.88s vs 30s+ budget
2. **Better Debugging**: Single behavior = faster root cause
3. **Clear Ownership**: Each module has dedicated test directory
4. **Scalable**: New behaviors = new files, not bloated existing
5. **Maintainable**: Small files are easier to review and modify

## Migration Status

| Priority | Module | Status |
|----------|--------|--------|
| P0 | auto_optimizer | ✅ Complete |
| P0 | analytics_store | ✅ Complete |
| P0 | api/main | ✅ Complete |
| P1 | validators | ✅ Complete |
| P1 | segmentation | ✅ Copied |
| P2 | timegpt | ✅ Complete (service/) |

## Next Steps

1. **Enforce Architecture**: Add CI check for test location
2. **Performance Monitoring**: Track unit test suite time
3. **Coverage Gates**: Maintain >80% unit test coverage
4. **Documentation**: Add behavior docs for each test file

---

**Last Updated**: 2026-04-23
**Test Count**: 46 unit + 77 integration + 69 domain = 192 tests
**Total Runtime**: ~15s (parallel)
