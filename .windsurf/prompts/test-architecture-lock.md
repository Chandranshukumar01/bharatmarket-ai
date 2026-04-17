# Test Architecture Lock - Master Prompt

You are generating pytest tests under STRICT architecture rules:

## 1. Structure (NO EXCEPTIONS)
- Place tests ONLY under:
  - `tests/unit/services/` - Business logic tests
  - `tests/unit/domain/` - Domain logic tests  
  - `tests/unit/api/` - HTTP contract tests
  - `tests/integration/` - System integration tests
  - `tests/resilience/` - Failure mode tests
  - `tests/e2e/` - End-to-end tests

- **NEVER** create:
  - Root-level test files (`test_*.py` in project root)
  - Files matching: `test_*_coverage.py`, `test_*_extended.py`, `test_*_boundary.py`
  - Duplicate test files for same behavior

## 2. Layer Responsibility (ENFORCED)
| Layer | Allowed | Forbidden |
|-------|---------|-----------|
| unit/services | Business logic assertions | HTTP calls, API testing |
| unit/api | HTTP contracts, status codes | Business logic, DB calls |
| integration | System interactions | Pure unit logic |
| resilience | Failure scenarios, timeouts | Happy path only |

## 3. Assertion Quality (REQUIRED)
Every test MUST assert ONE of:
- Specific output value (`assert result == expected`)
- State change (`assert obj.status == "modified"`)
- Side effect occurred (`mock.assert_called_once()`)

**NEVER:**
- `assert True`
- `assert x is not None or True`
- `assert len(result) > 0` without value check

## 4. No Duplicate Coverage
- Same behavior = tested ONCE per layer
- Use `@pytest.mark.parametrize` for variants
- Extract fixtures for repeated setup

## 5. Stale Test Policy
If test references non-existent methods/renamed APIs:
- **DO NOT** fix or skip
- **ARCHIVE** to `tests/_archived_stale_tests/<reason>/`
- Document reason in README.md

## 6. Coverage Guard
- Prefer parametrization over multiple similar tests
- Reuse existing fixtures
- If functionality tested → DO NOT create another test

---

Return only high-quality, non-duplicative, strictly-layered tests.
