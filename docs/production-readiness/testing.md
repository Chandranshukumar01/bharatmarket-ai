# Test Coverage & Quality Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Test Coverage & Quality Production Readiness Assessment

**Purpose**: This document validates the test strategy, coverage metrics, and quality gates required to ensure code reliability and prevent regressions in production.

**Scope**:
- 2,715 test functions across 195+ test files
- Unit, integration, E2E, and regression test tiers
- Coverage analysis (current ~35% vs target 85%)
- Test automation in CI/CD
- Quality metrics and gates
- Known gaps and remediation plan

**Operational Use**:
- Test strategy reference
- Coverage improvement roadmap
- CI/CD gate configuration
- Quality metric tracking

---

## 2. Test Inventory

### 2.1 Test Count Summary

| Test Tier | Files | Test Functions | Target | Status |
|-----------|-------|---------------|--------|--------|
| **Unit Tests** | ~140 | ~1,800 | 2,000+ | 🟡 |
| **Integration Tests** | 12 | ~150 | 200+ | 🟡 |
| **E2E Tests** | 2 | ~20 | 50+ | 🔴 |
| **Architecture Tests** | 5 | ~50 | 50+ | ✅ |
| **Load Tests** | 3 | ~15 | 30+ | 🔴 |
| **Chaos Tests** | 1 | ~10 | 20+ | 🔴 |
| **Regression Tests** | 38 | ~700 | 800+ | 🟡 |
| **TOTAL** | **195+** | **2,715** | **3,000+** | **🟡** |

### 2.2 Test File Organization

```
tests/
├── api/                          # API route tests
│   ├── test_campaign_stream.py
│   └── test_campaign_stream_deep.py
├── architecture/                 # Architecture governance tests
│   ├── test_asgi_contract.py
│   ├── test_async_task_safety.py
│   ├── test_logger_enforcement.py
│   └── ...
├── chaos/                        # Chaos engineering tests
│   └── test_chaos_suite.py
├── db/
│   └── repositories/             # Repository tests
├── e2e/                          # End-to-end tests
│   └── ...                       # ⚠️ Incomplete
├── fixtures/                     # Test fixtures
│   ├── consent_fixtures.py
│   └── ...
├── integration/                  # Integration tests
│   ├── test_campaign_stream.py
│   ├── test_integration_auth.py
│   ├── test_integration_baseline.py
│   └── ...
├── load/                         # Load testing
│   ├── locustfile.py
│   ├── locustfile_advanced.py
│   └── test_cache_stampede.py
├── services/                     # Service unit tests
│   ├── test_auto_optimizer.py
│   ├── test_input_validation.py
│   └── ...
├── unit/                         # Pure unit tests
└── test_*.py                     # Deep/coverage tests (195 files)
```

### 2.3 Top Test Files by Coverage

| Test File | Test Functions | Target Module | Status |
|-----------|---------------|--------------|--------|
| `test_auto_optimizer_deep.py` | 79 | `auto_optimizer.py` | ✅ |
| `test_timegpt_service.py` | 58 | `timegpt_service.py` | ✅ |
| `test_competitive_intelligence_deep.py` | 56 | `competitive_intelligence.py` | ✅ |
| `test_search_service_deep.py` | 49 | `search_service.py` | ✅ |
| `test_llm_guardrails_deep.py` | 46 | `llm_guardrails.py` | ✅ |
| `test_prediction_cache_deep.py` | 46 | `prediction_cache.py` | ✅ |
| `test_segmentation_service_deep.py` | 41 | `segmentation_service.py` | ✅ |
| `test_cache_manager_deep.py` | 36 | `cache_manager.py` | ✅ |
| `test_persistence_deep.py` | 36 | `persistence.py` | ✅ |

---

## 3. Test Tier Definitions

### 3.1 Unit Tests (< 1s each)

**Definition**: Fast, isolated tests with no external dependencies

| Aspect | Requirement |
|--------|-------------|
| **Scope** | Single function/class |
| **Dependencies** | All mocked |
| **Execution Time** | < 1 second per test |
| **Parallelization** | xdist compatible |
| **Coverage Target** | 80% per module |

**Example**:
```python
# tests/services/test_example.py
def test_calculate_roi_basic():
    """Unit test with no dependencies."""
    result = calculate_roi(revenue=1000, cost=500)
    assert result == 2.0
```

**Execution**:
```bash
py -3.12 -m pytest tests/ -m "unit" -x --tb=line \
  --ignore=tests/integration \
  --ignore=tests/e2e \
  --ignore=tests/load \
  -n auto
```

### 3.2 Integration Tests (1-5s each)

**Definition**: Tests with real external services (PostgreSQL, Redis)

| Aspect | Requirement |
|--------|-------------|
| **Scope** | Service + 1-2 dependencies |
| **Dependencies** | PostgreSQL, Redis (real) |
| **Execution Time** | 1-5 seconds per test |
| **Services** | testcontainers or real |
| **Coverage Target** | 60% of integration paths |

**Example**:
```python
# tests/integration/test_campaigns.py
@pytest.mark.integration
async def test_create_campaign_with_db(client, db_session):
    """Integration test with real database."""
    response = await client.post("/api/v1/campaigns/generate", json={...})
    assert response.status_code == 200
    # Verify in database
    campaign = await db_session.get(Campaign, response.json()["id"])
    assert campaign is not None
```

**Execution**:
```bash
py -3.12 -m pytest tests/integration/ -v --tb=short \
  -m "integration and not slow" \
  --timeout=300
```

### 3.3 End-to-End Tests (> 5s each)

**Definition**: Full user journey tests through API

| Aspect | Requirement |
|--------|-------------|
| **Scope** | Full user journey |
| **Dependencies** | All real services |
| **Execution Time** | 5-30 seconds per test |
| **Environment** | Staging or local |
| **Coverage Target** | 10 critical journeys |

**Current Status**: ⚠️ Incomplete - 2 files, ~20 tests

**Required Journeys**:
1. Signup → Create campaign → View results
2. Login → View analytics → Export PDF
3. Admin: Create → Update → Delete campaign
4. Error handling: Invalid input → Error message
5. Edge case: Large payload handling

**Execution**:
```bash
# Currently not in CI
py -3.12 -m pytest tests/e2e/ -v --tb=short
```

### 3.4 Architecture Tests

**Definition**: Tests validating architectural constraints

| Test | Purpose |
|------|---------|
| `test_asgi_contract.py` | ASGI compliance |
| `test_async_task_safety.py` | No fire-and-forget tasks |
| `test_logger_enforcement.py` | Structured logging compliance |

**Execution**:
```bash
py -3.12 -m pytest tests/architecture/ -v --maxfail=1
```

### 3.5 Load Tests

**Definition**: Performance and concurrency validation

| Test | Purpose | Status |
|------|---------|--------|
| `locustfile.py` | Basic load testing | ✅ |
| `locustfile_advanced.py` | LLM-specific metrics (TTFT, ITL) | ✅ |
| `test_cache_stampede.py` | Cache stampede prevention | ✅ |

**Execution**:
```bash
# Requires running server
locust -f tests/load/locustfile_advanced.py \
  --host http://localhost:8000 \
  --headless -u 100 -r 10 --run-time 60s
```

**CI Status**: ❌ Not running in CI (requires live server)

---

## 4. Coverage Analysis

### 4.1 Current Coverage Status

| Module | Target | Current (from README) | Gap |
|--------|--------|----------------------|-----|
| **backend/api/** | 90% | ~35% | 🔴 -55% |
| **backend/services/** | 85% | ~35% | 🔴 -50% |
| **backend/models/** | 95% | ~60% | 🔴 -35% |
| **backend/db/** | 90% | ~20% | 🔴 -70% |
| **backend/middleware/** | 80% | ~40% | 🔴 -40% |
| **OVERALL** | **85%** | **~35%** | **🔴 -50%** |

### 4.2 Coverage Gate Configuration

```python
# scripts/check_coverage.py
# Usage: python scripts/check_coverage.py --min-coverage=85 --xml-file=coverage.xml

def check_coverage(xml_path: str, min_coverage: float) -> dict:
    actual_coverage = parse_coverage_xml(xml_path)
    actual_percent = actual_coverage * 100
    passed = actual_percent >= min_coverage
    
    return {
        "passed": passed,
        "actual": actual_percent,
        "required": min_coverage,
        "message": (
            f"✅ Coverage {actual_percent:.1f}% meets minimum {min_coverage}%"
            if passed
            else f"❌ Coverage {actual_percent:.1f}% below minimum {min_coverage}%"
        ),
    }
```

**CI Integration** (currently requires 90% but actual is 35%):
```yaml
# .github/workflows/ci-cd.yml:84
pytest tests/ -v --cov=backend --cov-report=xml \
  --ignore=tests/test_integration_campaigns.py \
  --cov-fail-under=90  # 🔴 This will fail with current coverage
```

### 4.3 Coverage Report Generation

```bash
# Generate coverage report
py -3.12 -m pytest tests/ --cov=backend --cov-report=html --cov-report=xml

# View HTML report
open htmlcov/index.html

# Check specific module
coverage report --include="backend/services/cache_manager.py"

# Generate badge
coverage-badge -o coverage.svg -f
```

### 4.4 Coverage Gap Analysis

| Priority | Module | Missing Lines | Risk Level |
|----------|--------|---------------|------------|
| P0 | `backend/api/routes/*.py` | ~500 | Critical - API untested |
| P0 | `backend/db/repositories/*.py` | ~200 | Critical - Data layer |
| P1 | `backend/services/attribution_service.py` | ~150 | High |
| P1 | `backend/services/analytics_store.py` | ~100 | High |
| P1 | `backend/middleware/*.py` | ~80 | High |
| P2 | `backend/services/optimization/*.py` | ~120 | Medium |
| P2 | `backend/models/campaign/*.py` | ~50 | Medium |

---

## 5. Test Automation

### 5.1 pytest Configuration

```ini
# pytest.ini
[pytest]
minversion = 8.0
addopts = -ra -q --strict-markers
xfail_strict = true
timeout = 30
markers =
    unit: Fast isolated tests (<1s each)
    integration: Tests requiring external services
    slow: Tests >5s or timing-dependent
    architecture: Tests validating architectural patterns
    vector: Tests requiring ChromaDB
    graph: Tests requiring Neo4j
    llm: Tests requiring LLM API calls
    persistence: Tests requiring database
    performance: Performance/benchmark tests
    security: Security-focused tests
testpaths = tests backend/tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
asyncio_mode = auto
asyncio_default_fixture_loop_scope = function
```

### 5.2 Test Execution Matrix

| Command | Scope | Time | CI Stage |
|---------|-------|------|----------|
| `pytest -m unit` | Unit only | < 30s | Quality Gates |
| `pytest tests/integration/` | Integration | < 5min | Integration Tests |
| `pytest tests/architecture/` | Architecture | < 1min | CI/CD |
| `pytest --cov=backend` | All with coverage | ~10min | CI/CD |
| `pytest tests/e2e/` | E2E | ~5min | ⚠️ Not in CI |
| `pytest tests/load/` | Load | ~2min | ⚠️ Not in CI |

### 5.3 Parallel Execution

```bash
# Using pytest-xdist
py -3.12 -m pytest tests/ -n auto  # Auto-detect CPU count
py -3.12 -m pytest tests/ -n 4      # 4 parallel workers

# With load balancing
py -3.12 -m pytest tests/ -n auto --dist=loadscope
```

### 5.4 Test Fixtures

| Fixture | Scope | Purpose | Location |
|---------|-------|---------|----------|
| `client` | Function | FastAPI TestClient | `conftest.py` |
| `db_session` | Function | Database session | `conftest.py` |
| `redis_client` | Function | Redis connection | `conftest.py` |
| `mock_llm` | Session | Mocked LLM service | `conftest.py` |
| `test_user` | Function | Authenticated user | `conftest.py` |
| `consent_audit_seeder` | Function | Consent test data | `fixtures/consent_fixtures.py` |

---

## 6. Quality Metrics

### 6.1 Test Quality Dashboard

| Metric | Target | Current | Measurement |
|--------|--------|---------|-------------|
| **Test Coverage** | 85% | ~35% | pytest-cov |
| **Test Pass Rate** | 100% | <STATUS> | CI results |
| **Test Duration** | < 10 min | ~10 min | CI logs |
| **Flaky Tests** | 0 | <COUNT> | CI history |
| **Mutation Score** | 70% | N/A | mutmut (not implemented) |
| **Code Duplication** | < 5% | N/A | SonarQube (not implemented) |

### 6.2 Flaky Test Detection

| Detection Method | Implementation | Status |
|----------------|---------------|--------|
| **Rerun on failure** | `pytest-rerunfailures` | ✅ |
| **Timeout enforcement** | `pytest-timeout` | ✅ (30s) |
| **Isolation verification** | `pytest-isolate` | ❌ Not implemented |
| **Flaky test quarantine** | Manual tracking | ⚠️ |

### 6.3 Test Debt Tracking

| Debt Item | Count | Priority | Action |
|-----------|-------|----------|--------|
| Missing unit tests | ~500 | P0 | Write tests |
| Missing integration tests | ~50 | P0 | Write tests |
| Missing E2E tests | ~30 | P1 | Write tests |
| Tests without assertions | ~20 | P1 | Add assertions |
| Slow tests (>5s) | ~40 | P2 | Optimize or mark |
| Tests with TODO/FIXME | ~15 | P2 | Fix or remove |

---

## 7. CI Integration

### 7.1 Quality Gates in CI

```yaml
# .github/workflows/quality-gates.yml
jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest tests/ -m "unit" -x --tb=line -n auto

  coverage-gate:
    needs: unit-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install -r requirements.txt
      - run: pytest tests/ --cov=backend --cov-report=xml
      - run: python scripts/check_coverage.py --min-coverage=85 --xml-file=coverage.xml --verbose
      - name: Upload to Codecov
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
          fail_ci_if_error: false

  quality-gates-summary:
    needs: [unit-tests, coverage-gate]
    if: always()
    steps:
      - name: Generate summary
        run: |
          echo "# Quality Gates Summary" >> $GITHUB_STEP_SUMMARY
          echo "| Gate | Status |" >> $GITHUB_STEP_SUMMARY
          echo "|------|--------|" >> $GITHUB_STEP_SUMMARY
          echo "| Unit Tests | ${{ needs.unit-tests.result }} |" >> $GITHUB_STEP_SUMMARY
          echo "| Coverage (85%) | ${{ needs.coverage-gate.result }} |" >> $GITHUB_STEP_SUMMARY
```

### 7.2 Test Artifacts

| Artifact | Path | Retention | Purpose |
|----------|------|-----------|---------|
| **Coverage XML** | `coverage.xml` | 90 days | Coverage tracking |
| **Coverage HTML** | `htmlcov/` | 30 days | Detailed report |
| **Test Results** | JUnit XML | 30 days | Test history |
| **Logs** | GitHub UI | 90 days | Debugging |

---

## 8. Remediation Plan

### 8.1 Coverage Improvement Roadmap

| Phase | Timeline | Target | Actions |
|-------|----------|--------|---------|
| **Phase 1** | Week 1-2 | 50% | Critical path testing |
| **Phase 2** | Week 3-4 | 65% | Service layer testing |
| **Phase 3** | Week 5-6 | 75% | API route testing |
| **Phase 4** | Week 7-8 | 85% | Edge cases & error paths |
| **Phase 5** | Ongoing | 85%+ | Maintenance & new code |

### 8.2 High-Priority Test Additions

| Module | Tests Needed | Effort | Owner |
|--------|--------------|--------|-------|
| `backend/api/routes/campaigns/*.py` | 20 tests | 3 days | <OWNER> |
| `backend/api/routes/analytics.py` | 15 tests | 2 days | <OWNER> |
| `backend/db/repositories/*.py` | 30 tests | 4 days | <OWNER> |
| `backend/services/attribution_service.py` | 10 tests | 2 days | <OWNER> |
| `backend/middleware/*.py` | 15 tests | 2 days | <OWNER> |

### 8.3 Testing Standards

```python
# Required test template
def test_<function_name>_<scenario>():
    """
    GIVEN: <precondition>
    WHEN: <action>
    THEN: <expected result>
    """
    # Arrange
    input_data = ...
    expected = ...
    
    # Act
    result = function_under_test(input_data)
    
    # Assert
    assert result == expected
    assert isinstance(result, ExpectedType)
```

---

## 9. Evidence Collection

### 9.1 Required Test Artifacts

| Artifact | Command | Location | Update Frequency |
|----------|---------|----------|-----------------|
| **Coverage Report** | `pytest --cov=backend --cov-report=html` | `htmlcov/` | Every PR |
| **Coverage Badge** | `coverage-badge` | `README.md` | Every PR |
| **Test Results** | `pytest --junitxml=results.xml` | CI artifacts | Every PR |
| **Flaky Test Report** | CI history analysis | `docs/quality/` | Weekly |
| **Coverage Trend** | Codecov/SonarQube | External dashboard | Continuous |

### 9.2 Evidence Storage

- **Coverage reports**: CI artifacts + Codecov
- **Test logs**: GitHub Actions retention (90 days)
- **Quality trends**: External dashboard
- **Coverage badge**: README.md

---

## 10. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| **Coverage** | 40% | 35 | 85% | 🔴 |
| **Test Count** | 20% | 70 | 90% | 🟡 |
| **Test Quality** | 15% | 60 | 85% | 🟡 |
| **CI Integration** | 15% | 75 | 90% | 🟡 |
| **Documentation** | 10% | 50 | 80% | 🔴 |
| **TOTAL** | 100% | **48** | **85%** | **🔴** |

---

## 11. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| TST-001 | Add tests for all API routes | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| TST-002 | Implement repository pattern tests | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| TST-003 | Create E2E test suite (Playwright) | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| TST-004 | Achieve 85% coverage | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| TST-005 | Add mutation testing (mutmut) | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| TST-006 | Implement flaky test detection | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| TST-007 | Add load tests to CI | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| TST-008 | Document testing standards | <OWNER> | P2 | <DATE> | 🔴 Not Started |

---

## 12. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| QA Lead | | | |
| Engineering Lead | | | |
| Test Engineer | | | |
| Product Owner | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 2 weeks>
