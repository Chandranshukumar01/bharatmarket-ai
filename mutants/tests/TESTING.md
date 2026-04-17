# BharatMarket AI Testing Guide

> **Rule of Thumb**: If a new engineer can't answer in 5 seconds "Where should I put this test?", the structure is too complex.

## 🎯 Testing Pyramid (Follow This)

```
       /\
      /  \    e2e/         (~5% - full user flows)
     /----\
    /      \  integration/  (~20% - real DB/API)
   /--------\
  /          \ unit/        (~70% - pure logic)
 /____________\
```

**Golden Rules**:
1. Prefer `unit/` over `integration/`
2. Prefer `integration/` over `e2e/`
3. Keep `e2e/` minimal (expensive + flaky)

---

## 📁 Test Categories

### 1. `unit/` - Business Logic, No External Dependencies
**When to use**: Pure functions, business rules, edge cases, algorithms

```python
# ✅ CORRECT
# tests/unit/domain/test_validators.py
def test_validate_gst_valid():
    assert validate_gst("22AAAAA0000A1Z5") is True

# ❌ WRONG  
# tests/unit/test_api.py (touches API → should be integration/)
```

**Subfolders by Feature**:
```
unit/
├── auth/           # Authentication logic
├── domain/         # Business domain (validators, calculations)
├── privacy/        # Consent, data protection
├── predictions/    # Time series, forecasting
├── cache/          # Caching strategies
└── utils/          # Helper functions
```

---

### 2. `integration/` - Real Dependencies (DB, APIs, Services)
**When to use**: Database queries, API calls, service-to-service communication

```python
# ✅ CORRECT
# tests/integration/db/test_user_repository.py
async def test_user_create_persists():
    user = await UserRepository.create(db, name="Test")
    assert await db.get(User, user.id) is not None
```

**Subfolders by System**:
```
integration/
├── db/             # Database tests
├── api/            # API endpoint tests
├── observability/  # Metrics, logging
└── architecture/   # System architecture tests
```

---

### 3. `e2e/` - Full User Flows
**When to use**: End-to-end workflows, critical user paths

```python
# ✅ CORRECT
# tests/e2e/test_checkout_flow.py
def test_user_can_complete_purchase():
    # signup → login → add cart → checkout → payment
    pass
```

**Keep it SMALL**: Max 10-15 tests. If you have more, most should be integration tests.

---

### 4. `resilience/` - Failure Scenarios
**When to use**: Chaos testing, failure handling, circuit breakers, retries

```
resilience/
├── db_failure_test.py       # Database outage scenarios
├── circuit_breaker_test.py  # Circuit breaker logic
├── retry_logic_test.py      # Retry/backoff strategies
└── timeout_test.py          # Timeout handling
```

**Naming Rule**: Behavior-focused, not category-focused
```python
# ✅ CORRECT
resilience/db_failure_test.py
resilience/circuit_breaker_test.py

# ❌ WRONG
resilience/test_chaos_db.py
resilience/test_failure_circuit.py
```

---

### 5. `performance/` - Speed & Load
**When to use**: Response time, throughput, stress tests

```python
# ✅ CORRECT
# tests/performance/test_api_response_time.py
@pytest.mark.benchmark
async def test_prediction_endpoint_responds_under_500ms():
    response = await client.post("/predict", json=data)
    assert response.elapsed.total_seconds() < 0.5
```

---

### 6. `contracts/` - API/Data Schema Validation
**When to use**: Producer/consumer contracts, schema validation

```python
# ✅ CORRECT
# tests/contracts/test_prediction_api_schema.py
def test_prediction_response_matches_contract():
    schema = {"prediction": float, "confidence": float}
    response = client.post("/predict", json=data)
    assert_matches_schema(response.json(), schema)
```

---

### 7. `smoke/` - Quick Sanity Checks
**When to use**: "Does it start?" checks on every deploy

```python
# ✅ CORRECT
# tests/smoke/test_app_starts.py
def test_app_boots_without_errors():
    assert app.state.is_ready is True
```

---

### 8. `regression/` - Known Bug Protection
**When to use**: "Bug #123 never happens again"

**Rule**: Only add when bugs happen. Each test documents a past failure.

```python
# ✅ CORRECT
# tests/regression/test_issue_456_prediction_timeout.py
def test_prediction_does_not_hang_on_invalid_input():
    # Previously: infinite loop on None input
    with pytest.raises(ValidationError):
        predictor.predict(None)
```

---

## 🧠 Decision Tree

```
Writing a new test? Ask:

1. Does it touch external systems? (DB, API, services)
   ├── No → unit/
   └── Yes → continue

2. Is it testing one integration or full workflow?
   ├── One system → integration/
   └── Full user flow → e2e/

3. Is it about failure/scale/contracts?
   ├── Failure/chaos → resilience/
   ├── Speed/load → performance/
   └── Schema/compatibility → contracts/
```

---

## 🚫 What NOT to Do

| Don't | Do Instead |
|-------|------------|
| `tests/unit/validation/` | `tests/unit/domain/` (by feature) |
| `tests/unit/invariants/` | `tests/unit/domain/` |
| `tests/chaos/` | `tests/resilience/` |
| `tests/failure/` | `tests/resilience/` |
| `tests/load/` | `tests/performance/` |
| `tests/data_contracts/` | `tests/contracts/` |
| `tests/observability/` | `tests/integration/observability/` |
| `tests/shadow/` | Environment config, not tests |
| `tests/production/` | Environment config, not tests |
| `tests/slo/` | Monitoring concern, not test folder |

---

## 📝 Naming Conventions

**Files**: `behavior_under_test_test.py`
```
✅ prediction_service_test.py
✅ gst_validator_test.py
✅ db_retry_logic_test.py

❌ test_chaos_prediction.py
❌ test_validators.py
❌ test_failure_db.py
```

**Functions**: `test_should_expected_behavior_when_condition`
```python
✅ def test_should_return_valid_prediction_when_input_valid()
✅ def test_should_raise_error_when_gst_invalid()

❌ def test_prediction()
❌ def test_gst()
```

---

## 🚀 Running Tests

```bash
# Run all tests
pytest

# Run by category
pytest tests/unit/                    # Fast (should be < 30s)
pytest tests/integration/             # Medium
pytest tests/e2e/                     # Slow
pytest tests/resilience/              # Chaos tests
pytest tests/performance/             # Benchmarks

# Run specific feature
pytest tests/unit/domain/
pytest tests/integration/api/

# Run with coverage
pytest tests/unit/ --cov=apps.backend
```

---

## ✅ CI Pipeline Mapping

```yaml
# PR checks (fast feedback)
- pytest tests/unit/ --cov=50%

# Pre-merge checks
- pytest tests/integration/ --tb=short

# Nightly/Release
- pytest tests/e2e/ -x
- pytest tests/resilience/ --max-fail=3
- pytest tests/performance/ --benchmark-only

# Deploy gates
- pytest tests/smoke/ -x
```

---

## 🎯 Quality Gates

| Category | Target Coverage | Max Duration |
|----------|----------------|--------------|
| unit/ | 70%+ | < 30 seconds |
| integration/ | 50%+ | < 2 minutes |
| e2e/ | N/A (behavior focus) | < 5 minutes |
| resilience/ | N/A (scenario focus) | < 3 minutes |

---

## 📚 Resources

- [Testing Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html)
- [Google Testing Blog](https://testing.googleblog.com/)
- [BharatMarket Architecture](../../docs/ARCHITECTURE.md)

---

**Remember**: A good test system is not the most complete one — it's the one people can actually use consistently.
