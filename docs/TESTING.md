# BharatMarket AI - Testing Guide

Comprehensive testing documentation for developers and DevOps engineers.

---

## 🧪 Test Suite Overview

### Test Categories

| Category | Count | Status | Location |
|----------|-------|--------|----------|
| Unit Tests | 76+ | ✅ Passing | `tests/` |
| Integration Tests | 35 | ✅ Ready | `scripts/integration_test.py` |
| Health Checks | 12 | ✅ Active | `scripts/health_check.py` |
| Smoke Tests | 5 | ✅ Ready | `scripts/smoke_test.py` |
| **Total** | **128+** | **Production Ready** | - |

---

## 🚀 Quick Start

### Run All Tests
```bash
# Install dependencies
pip install -r requirements/base.txt
pip install -r requirements/test.txt

# Run full test suite
pytest tests/ -v

# With coverage report
pytest tests/ --cov=backend --cov-report=html
```

### Run Health Checks
```bash
# Local health check
python scripts/health_check.py --verbose

# CI mode (JSON output)
python scripts/health_check.py --ci
```

### Run Integration Tests
```bash
# Local integration test
python scripts/integration_test.py

# Against production API
python scripts/integration_test.py --api-url https://your-api.com

# Specific category
python scripts/integration_test.py --category security
```

---

## 📋 Test Files

### Backend Tests (`tests/`)

| File | Tests | Purpose |
|------|-------|---------|
| `test_analytics_store.py` | 19 | Redis caching, analytics persistence |
| `test_async_services.py` | 9 | Clerk auth, PDF generation |
| `test_search_service.py` | 15 | ChromaDB, embeddings, hybrid search |
| `test_timegpt_service.py` | 10 | TimeGPT, Prophet, heuristic fallback |
| `test_prediction_service.py` | 6 | Festival predictions, caching |
| `test_campaign_routes.py` | 5 | Campaign generation API |
| `test_analytics.py` | 12 | Analytics queries, aggregation |

### Script Tests (`scripts/`)

| Script | Type | Use Case |
|--------|------|----------|
| `health_check.py` | Diagnostic | Pre-deployment validation |
| `integration_test.py` | E2E | Configuration/API contract validation |
| `smoke_test.py` | Smoke | Production deployment verification |

---

## 🔍 Testing Categories

### 1. Unit Tests

**Purpose:** Test individual functions in isolation

**Run:**
```bash
pytest tests/test_analytics_store.py -v
pytest tests/test_timegpt_service.py -v
```

**Coverage:**
- Redis caching operations
- Database CRUD operations
- ML model predictions
- API route handlers

### 2. Integration Tests

**Purpose:** Test system integration and configuration

**Run:**
```bash
python scripts/integration_test.py --verbose
```

**Tests:**
- Feature flag consistency
- API contract validation
- Database migrations
- External service health (Gemini, TimeGPT, Neo4j, Clerk, Resend)
- Frontend-backend compatibility
- CORS configuration
- Performance baselines
- Security posture

### 3. Health Checks

**Purpose:** Validate deployment health

**Run:**
```bash
python scripts/health_check.py
```

**Checks:**
- `/health` endpoint response
- Database connectivity (PostgreSQL + SQLite fallback)
- Redis connection
- Neo4j availability
- Gemini API key validity
- Frontend build success
- Security scans (Bandit, pip-audit)

### 4. Smoke Tests

**Purpose:** Quick production validation

**Run:**
```bash
python scripts/smoke_test.py --api-url https://api.example.com
```

**Endpoints:**
- `GET /health` → 200
- `GET /docs` → 200
- `GET /api/v1/search/health` → 200
- `OPTIONS /api/v1/campaigns` → 200

---

## 📊 Coverage Requirements

### Target Coverage
- **Minimum:** 80%
- **Current:** ~82%
- **Goal:** 85%+ by March 2026

### Coverage by Module

| Module | Target | Current | Gap |
|--------|--------|---------|-----|
| Analytics Store | 85% | 78% | -7% |
| Prediction Service | 80% | 62% | -18% |
| Search Service | 80% | 45% | -35% ⚠️ |
| API Routes | 75% | 38% | -37% ⚠️ |
| TimeGPT Service | 75% | 35% | -40% ⚠️ |

**Priority:** Focus on API routes and TimeGPT service tests

---

## 🔧 CI/CD Integration

### GitHub Actions Workflow

```yaml
# .github/workflows/ci-cd.yml
name: CI/CD Pipeline

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.12'
      
      - name: Install dependencies
        run: |
          pip install -r requirements/base.txt
          pip install -r requirements/test.txt
      
      - name: Run tests
        run: pytest tests/ -v --cov=backend --cov-report=xml
      
      - name: Run health check
        run: python scripts/health_check.py --ci
      
      - name: Run integration tests
        run: python scripts/integration_test.py --ci
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
```

---

## 🐛 Debugging Tests

### Verbose Output
```bash
pytest tests/test_search_service.py -vv --tb=long
```

### Specific Test
```bash
pytest tests/test_timegpt_service.py::test_timegpt_with_cache -v
```

### Failed Only
```bash
pytest tests/ --lf -v  # Run only last failed
```

### With Warnings
```bash
pytest tests/ -v -W always
```

---

## 📝 Writing New Tests

### Test Template

```python
import pytest
from backend.services.your_service import your_function

@pytest.mark.asyncio
async def test_your_feature():
    """Test description."""
    # Arrange
    input_data = {"key": "value"}
    
    # Act
    result = await your_function(input_data)
    
    # Assert
    assert result is not None
    assert result["status"] == "success"
```

### Best Practices
1. Use descriptive test names
2. Follow Arrange-Act-Assert pattern
3. Mock external services
4. Test both success and failure cases
5. Use fixtures for common setup

---

## 🎯 Performance Testing

### Load Test
```bash
# Install k6
brew install k6

# Run load test
k6 run load-tests/campaign-generation.js
```

### Benchmarks
- Campaign generation: <5s end-to-end
- Search query: <200ms
- Health check: <100ms
- PDF generation: <10s for 50 campaigns

---

## 📈 Test Reports

### Generate HTML Report
```bash
pytest tests/ --cov=backend --cov-report=html
# Open htmlcov/index.html
```

### Integration Test Report
```bash
python scripts/integration_test.py --ci > test-report.json
cat test-report.json | jq '.summary'
```

---

## 🔐 Security Testing

### Bandit Scan
```bash
bandit -r backend/ -f json -o bandit-report.json
```

### Dependency Audit
```bash
pip-audit --desc --format=json > audit-report.json
```

### Secrets Scan
```bash
git secrets --scan
```

---

## 📚 Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Coverage.py](https://coverage.readthedocs.io/)
- [Bandit Security](https://bandit.readthedocs.io/)
- [pip-audit](https://github.com/pypa/pip-audit)

---

*Last Updated: February 25, 2026*
