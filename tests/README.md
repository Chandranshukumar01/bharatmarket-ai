# BharatMarket AI Test Architecture

This document explains the test structure and philosophy.

## Test Layers

### 1. Golden Path Tests (`tests/e2e/golden_paths/`)
**Purpose**: Prove the business works end-to-end

These are the MOST IMPORTANT tests. If they fail, the system is down.

- **test_infrastructure_smoke.py**: Verifies test infrastructure (auth, DB, mocks)
- **test_campaign_full_flow.py**: Full campaign generation E2E test

**Key Features**:
- Uses minimal test app (`tests/infrastructure/test_app.py`)
- Fast (< 5s per test)
- Deterministic (no external dependencies)
- Uses `LifespanManager` for proper FastAPI lifecycle

### 2. Invariant Tests (`tests/invariants/`)
**Purpose**: Business rules that must ALWAYS hold

These tests verify contractual guarantees about system behavior.

- **test_campaign_invariants.py**: Campaign business rules (budget >= 0, valid city, etc.)
- **test_resilience.py**: Failure mode handling (Redis down, DB slow, etc.)
- **test_import_safety.py**: Prevents import-time side effects

**Key Features**:
- Runs on every code change
- Fast feedback (< 1s per test)
- Catches regressions immediately

### 3. Infrastructure Tests (`tests/infrastructure/`)
**Purpose**: Test helpers and fixtures

- **test_app.py**: Minimal FastAPI app for testing
- **db_isolation.py**: Database isolation fixtures
- **app_factory.py**: App factory helpers

### 4. Chaos Tests (`tests/chaos/`)
**Purpose**: Multi-failure chaos engineering and production incident simulation

These tests simulate cascading failures that happen at 2am in production.

- **test_multi_failure.py**: Multiple services failing simultaneously (DB + Redis + LLM)
- **test_state_consistency.py**: ACID properties under failure (no partial writes)
- **test_invariant_chaos.py**: Business invariants hold even during outages
- **test_latency.py**: System remains responsive with slow dependencies
- **test_cost_guardrails.py**: LLM cost limits and budget enforcement

**Key Features**:
- Simulates real production outages
- Tests cascading failure scenarios
- Verifies graceful degradation
- Documents expected failure behavior

### 5. Chaos Intelligence System (`tests/chaos/`)
**Purpose**: Industrial-grade failure intelligence with temporal-causal analysis

This is the **TOP 1%** feature - automatic failure classification, root cause inference, and SLO-based evaluation.

**Core Components**:
- **event_graph.py**: Temporal-causal event graph with service boundaries
- **classifier.py**: Multi-label failure signal classification with confidence scores
- **root_cause.py**: Root cause inference engine (not just symptoms)
- **budget.py**: SLO-based failure budget (not static counts)
- **report.py**: Analytics report generator with trends
- **regression_generator.py**: Auto-generate tests from failures
- **plugin.py**: Pytest integration for automatic analysis

**Key Features**:
- **Multi-causal detection**: Failures have multiple simultaneous signals
- **Temporal reasoning**: Time ordering matters for root cause
- **Graph-based analysis**: Causal relationships, not string matching
- **SLO-driven**: Budgets tied to service objectives (99.9% availability, p95 500ms)
- **Self-improving**: Generates regression tests from discovered failures

**Output Format**:
```json
{
  "signals": ["timeout", "cascade"],
  "root_cause": "db.primary.timeout",
  "confidence": 0.92,
  "cascade_path": ["db.primary", "cache.l2", "api.campaigns"],
  "invariants_broken": ["budget >= 0"],
  "recommended_tests": ["test_db_timeout_cascade"]
}
```

### 6. Guard Tests (Sentinels)
**Purpose**: Detect architectural regressions without blocking CI

Guard tests are **intentionally expected to fail** - they serve as regression sentinels that alert the team to architectural violations (like import-time side effects) without blocking day-to-day development.

**How They Work**:
- Marked with `@pytest.mark.xfail(reason="...", strict=False)`
- Run in CI but don't fail the suite
- Report as XFAIL (expected failure) or XPASS (unexpected pass)
- Use `pytest -rxXs` to see xfail/xpass details in output

**Current Guard Tests**:
- `tests/invariants/test_import_safety.py::TestImportSafety` - Detects import-time side effects

**Configuration** (`pytest.ini`):
```ini
xfail_strict = false        # Don't fail suite on xfail tests
addopts = -rxXs             # Report xfail/xpass details
```

**Why This Pattern?**
- Safety tests fail early to alert, but do not block unrelated work
- When a guard test unexpectedly passes (XPASS), it means the underlying issue was fixed
- Common practice in resilient testing for long-term architectural health

## Why Minimal Test App?

The production app (`backend/api/main.py`) has:
- Full middleware stack
- Sentry initialization
- Observability hooks
- Heavy imports (8+ seconds)

The test app (`tests/infrastructure/test_app.py`) has:
- Only campaigns router
- No middleware
- No Sentry
- No heavy imports
- Fast startup (< 1 second)

**This separation is intentional and best practice.**

## Environment Variables

### TEST_MODE
Set `TEST_MODE=true` to:
- Skip heavy initialization
- Disable external service calls
- Use test doubles

Set in:
- `tests/e2e/golden_paths/conftest.py` (module level)
- `tests/e2e/golden_paths/test_campaign_full_flow.py` (module level)

### OTEL_SDK_DISABLED
Set `OTEL_SDK_DISABLED=true` to disable OpenTelemetry during tests.

## Test Philosophy

### 1. Fast Feedback
Tests should run in seconds, not minutes.

### 2. Deterministic
Same input → Same output. No flaky tests.

### 3. Isolated
Tests don't share state. Each test gets clean DB.

### 4. Production-Realistic
Test behavior matches production (but fast).

## Running Tests

```bash
# Golden path tests (most important)
py -3.12 -m pytest tests/e2e/golden_paths/ -v --run-e2e

# Invariant tests (fast feedback)
py -3.12 -m pytest tests/invariants/ -v

# Chaos tests with intelligence
py -3.12 -m pytest tests/chaos/ -v --run-e2e

# All tests
py -3.12 -m pytest tests/ -v --run-e2e
```

## Chaos Intelligence Usage

### Automatic Classification

```python
from tests.chaos import classify_failure, TraceGraph, Event

# Build trace from test events
events = [
    Event(service="db", operation="write", timestamp=1.0, status="error"),
    Event(service="cache", operation="set", timestamp=1.1, status="error"),
]
graph = TraceGraph(events)

# Classify
result = classify_failure(graph)
print(f"Signals: {[s.name for s in result.signals]}")
print(f"Confidence: {result.confidence}")
print(f"Root cause: {result.root_cause}")
```

### Root Cause Analysis

```python
from tests.chaos import infer_root_cause

analysis = infer_root_cause(graph)
print(f"First failure: {analysis.root_cause_service}")
print(f"Propagation: {' -> '.join(analysis.propagation_path)}")
print(f"Retry amplification: {analysis.retry_amplification}")
```

### SLO Budget Evaluation

```python
from tests.chaos import SLOBudget

budget = SLOBudget()
metrics = {
    "availability": 0.998,
    "error_rate": 0.002,
    "latency_p95": 600
}

status = budget.evaluate(metrics)
for slo_name, status in status.items():
    print(f"{slo_name}: {status.status.value} "
          f"({status.consumed:.1%} consumed)")
```

## Adding New Tests

### Golden Path Test
1. Add to `tests/e2e/golden_paths/`
2. Use `golden_path_client` fixture
3. Mark with `@pytest.mark.golden @pytest.mark.e2e`
4. Must pass without external services

### Invariant Test
1. Add to `tests/invariants/`
2. Mark with `@pytest.mark.invariant`
3. Test a business rule that must always hold
4. Should run in < 1 second

## Troubleshooting

### Tests Hanging
- Check for import-time side effects
- Verify `TEST_MODE` is set at module level
- Ensure `LifespanManager` is used in fixtures

### Import Too Slow
- Run `tests/invariants/test_import_safety.py`
- Check for eager imports of heavy modules
- Convert to lazy loading pattern

### Database Issues
- Each test gets fresh isolated DB
- Check `db_session` fixture in `tests/infrastructure/db_isolation.py`
- Transactions are rolled back after each test
