# Backend Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Backend Production Readiness Assessment

**Purpose**: This document verifies that the FastAPI backend application meets industrial-grade production standards for deployment to Render (Docker), serving Indian SME customers with high availability, security, and performance at scale.

**Scope**:
- FastAPI 0.135+ application (`backend/api/`)
- 92 API endpoints across 26 route modules
- 60+ service modules (`backend/services/`)
- PostgreSQL, Redis, Neo4j, ChromaDB integration
- Authentication (Clerk JWT) and authorization
- Health checks, observability, monitoring
- Load testing (10k RPS target)

**Operational Use**:
- Pre-deployment readiness review (PRR) checklist
- Incident response reference for backend issues
- API contract documentation for frontend integration
- Performance baseline and regression tracking

---

## 2. Architecture Overview

### 2.1 System Context Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Web App    │  │   Mobile     │  │   CLI Tool   │  │   Webhooks   │      │
│  │  (Next.js)   │  │  (Future)    │  │  (API Key)   │  │  (External)  │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
└─────────┼─────────────────┼─────────────────┼─────────────────┼────────────┘
          │                 │                 │                 │
          └─────────────────┴─────────────────┴─────────────────┘
                                    │
                         ┌──────────┴──────────┐
                         │   Cloudflare/WAF    │
                         │   (DDoS Protection)   │
                         └──────────┬──────────┘
                                    │
                         ┌──────────┴──────────┐
                         │    Load Balancer    │
                         │    (Render/Vercel)  │
                         └──────────┬──────────┘
                                    │
┌───────────────────────────────────┴──────────────────────────────────────────┐
│                           FASTAPI APPLICATION                                │
│  ┌─────────────────────────────────────────────────────────────────────────┐  │
│  │                         MIDDLEWARE STACK                               │  │
│  │  Security Headers → Rate Limit → Clerk Auth → Timeout → CORS           │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
│                                    │                                         │
│  ┌─────────────────────────────────┴─────────────────────────────────────┐   │
│  │                         API ROUTES (92 endpoints)                    │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │   │
│  │  │ Campaigns│ │ Analytics│ │Predictions│ │ Segments│ │  Search  │   │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘   │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │   │
│  │  │Forecasting│ │Webhooks  │ │   PDF    │ │ Privacy │ │  Admin   │   │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│  ┌─────────────────────────────────┴─────────────────────────────────────┐   │
│  │                         SERVICE LAYER (60+ modules)                  │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐        │   │
│  │  │   Gemini   │ │  TimeGPT   │ │Segmentation│ │Attribution │        │   │
│  │  │  Service   │ │  Service   │ │  Service   │ │  Service   │        │   │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘        │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐        │   │
│  │  │   Cache    │ │    RAG     │ │Auto-Optimiz│ │   LTV      │        │   │
│  │  │  Manager   │ │  (Chroma)  │ │    er     │ │Prediction  │        │   │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
└────────────────────────────────────┼────────────────────────────────────────┘
                                     │
┌────────────────────────────────────┼────────────────────────────────────────┐
│                         DATA LAYER                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │  PostgreSQL  │  │    Redis     │  │    Neo4j     │  │   ChromaDB   │    │
│  │  (Primary)   │  │   (Cache)    │  │  (Graph/Attr)│  │   (Vectors)  │    │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Inventory

| Component | Files | Responsibility | Dependencies |
|-----------|-------|---------------|--------------|
| **API Layer** | `backend/api/main.py`, `routes/*.py` | HTTP interface, routing | FastAPI, Pydantic |
| **Middleware** | `backend/api/middleware.py`, `clerk_auth.py` | Cross-cutting concerns | Clerk, Starlette |
| **Services** | `backend/services/*.py` | Business logic | External APIs, DB |
| **Models** | `backend/models/*.py` | Schemas, DB models | Pydantic, SQLAlchemy |
| **Repositories** | `backend/db/repositories/*.py` | Data access | asyncpg |
| **Observability** | `backend/observability/*.py` | Metrics, tracing, logging | Prometheus, OTel |
| **Cache** | `backend/services/cache*.py` | 4-tier caching | Redis, SQLite |
| **Vector Store** | `backend/services/vector_store/*.py` | Embeddings, search | ChromaDB |

---

## 3. API Definition

### 3.1 Endpoint Inventory (92 Total)

| Category | Prefix | Endpoints | Status | Documentation |
|----------|--------|-----------|--------|---------------|
| **Health** | `/health/*` | 5 | ✅ | Auto-generated |
| **Campaigns** | `/api/v1/campaigns/*` | 8 | ✅ | In code |
| **Analytics** | `/api/v1/analytics/*` | 9 | ✅ | Partial |
| **Predictions** | `/api/v1/predictions/*` | 3 | ✅ | Partial |
| **Forecasting** | `/api/v1/forecasting/*` | 7 | ✅ | Partial |
| **Segments** | `/api/v1/segments/*` | 6 | ✅ | Partial |
| **Attribution** | `/api/v1/attribution/*` | 3 | ⚠️ | Missing |
| **Optimization** | `/api/v1/optimization/*` | 9 | ⚠️ | Missing |
| **Search** | `/api/v1/search/*` | 3 | ✅ | Partial |
| **Webhooks** | `/api/v1/webhooks/*` | 8 | ⚠️ | Missing |
| **PDF** | `/api/v1/pdf/*` | 3 | ⚠️ | Missing |
| **Emails** | `/api/v1/emails/*` | 3 | ⚠️ | Missing |
| **History** | `/api/v1/history/*` | 2 | ✅ | Partial |
| **Budget** | `/api/v1/budget/*` | 1 | ⚠️ | Missing |
| **Evaluation** | `/api/v1/evaluation/*` | 3 | ⚠️ | Missing |
| **Privacy** | `/api/v1/privacy/*` | 7 | ✅ | DPDPA compliant |
| **Admin** | `/admin/*` | 5 | 🔒 | Internal |
| **Developer** | `/developer/*` | 5 | 📊 | Playground |
| **Competitive** | `/competitive/*` | 5 | ⚠️ | Missing |
| **Demo** | `/api/v1/demo/*` | 2 | ✅ | Public |

### 3.2 API Versioning Strategy

**Current Version**: v1 (2024-2026)

| Rule | Implementation |
|------|---------------|
| URL Versioning | `/api/v1/` prefix on all endpoints |
| Breaking Changes | Require new major version (v2) |
| Deprecation Window | 90 days notice via `Sunset` header |
| Documentation | OpenAPI auto-generated at `/openapi.json` |
| Client Support | Version negotiation via `Accept-Version` header |

### 3.3 Error Response Standard

```json
{
  "detail": "Validation error message",
  "errors": [
    {
      "loc": ["body", "city"],
      "msg": "City must be one of: jaipur, lucknow, surat, mumbai",
      "type": "value_error"
    }
  ],
  "request_id": "req_abc123",
  "timestamp": "2026-04-01T12:00:00Z"
}
```

| HTTP Status | Usage | Retryable |
|-------------|-------|-----------|
| 200 | Success | N/A |
| 201 | Created | N/A |
| 400 | Bad Request (client error) | No |
| 401 | Unauthorized | No (re-auth needed) |
| 403 | Forbidden | No |
| 404 | Not Found | No |
| 422 | Validation Error | No |
| 429 | Rate Limited | Yes (exponential backoff) |
| 500 | Server Error | Yes (3 retries) |
| 503 | Service Unavailable | Yes (circuit breaker) |

---

## 4. Database & Schema Contracts

### 4.1 Database Architecture

| Database | Role | Connection Pool | Backup Strategy |
|----------|------|-----------------|-----------------|
| **PostgreSQL** | Primary data | asyncpg (20 connections) | Daily snapshots |
| **Redis** | Cache, sessions | redis-py (async) | AOF + RDB |
| **Neo4j** | Graph attribution | Official driver | Daily export |
| **ChromaDB** | Vector search | In-memory + persistence | Weekly snapshots |
| **SQLite** | L3 cache | aiosqlite (async) | File backup |

### 4.2 Schema Migrations

| Migration | Date | Tables/Columns | Status |
|-----------|------|---------------|--------|
| `c840d22bdf96` | 2024-Q3 | Initial schema (campaigns, users, analytics) | ✅ Applied |
| `aa5dfe5404ab` | 2024-Q4 | DPDPA tables (consent, grievances, audits) | ✅ Applied |
| `a1b2c3d4e5f6` | 2025-Q1 | AIops persistence (optimization, predictions) | ✅ Applied |
| `fix_consent_audits_nullable` | 2025-Q1 | Consent audit fixes | ✅ Applied |

**Migration Verification**:
```bash
alembic current          # Show current revision
alembic history          # Show all migrations
alembic check            # Verify no drift
```

### 4.3 Repository Pattern Status

| Entity | Repository Exists | Location | Test Coverage |
|--------|------------------|----------|---------------|
| Campaign | ❌ Missing | N/A | 0% |
| User | ❌ Missing | N/A | 0% |
| Analytics | ❌ Missing | N/A | 0% |
| Grievance | ✅ Yes | `backend/db/repositories/grievance.py` | < 50% |
| Consent | ❌ Missing | N/A | 0% |
| Attribution | ❌ Missing | N/A | 0% |

**⚠️ CRITICAL**: Most services lack proper repository pattern, using direct DB queries.

---

## 5. Service Health & Dependency Fallbacks

### 5.1 Health Check Endpoints

| Endpoint | Path | Checks | Critical | SLA Target |
|----------|------|--------|----------|------------|
| **Liveness** | `/health/live` | Process alive | Yes | 100% |
| **Readiness** | `/health/ready` | PostgreSQL + Redis | Yes | 99.9% |
| **Metrics** | `/health/metrics/custom` | Prometheus | No | 99% |
| **Debug Echo** | `/debug/echo` | FastAPI only | No | 99% |
| **Debug DB** | `/debug/db-ping` | PostgreSQL | Diagnostic | N/A |

### 5.2 Dependency Status Matrix

| Dependency | Required | Health Check | Fallback | Circuit Breaker |
|------------|----------|------------|----------|----------------|
| PostgreSQL | ✅ Yes | `/health/ready` | Read-only mode | ❌ Not implemented |
| Redis | ✅ Yes | `/health/ready` | SQLite L3 cache | ❌ Not implemented |
| Neo4j | ⚠️ Optional | `/health/ready` | Simulation mode | ✅ Implemented |
| ChromaDB | ⚠️ Optional | Lazy init | Skip vector features | ✅ Implemented |
| TimeGPT | ⚠️ Optional | N/A | Statistical fallback | ✅ Implemented |
| Gemini | ⚠️ Optional | N/A | Mock responses | ✅ Implemented |
| Clerk JWKS | ✅ Yes | Cached | 24h cache | ✅ Implemented |

### 5.3 Graceful Degradation

```python
# Current implementation (backend/api/main.py:428-474)
async def readiness_probe(fail_on_degraded: bool = True):
    # Critical: Postgres + Redis
    # Optional: Neo4j (simulation mode)
    # Status: healthy | degraded | unhealthy
```

| Scenario | Behavior | User Impact |
|----------|----------|-------------|
| Redis down | Degraded mode, SQLite cache | Slower responses |
| Neo4j down | Simulation mode | Estimated attribution |
| TimeGPT down | Statistical fallback | Reduced accuracy |
| Gemini down | Mock responses | Demo mode only |
| Postgres down | Unhealthy (503) | Service unavailable |

---

## 6. Authentication & Authorization

### 6.1 Clerk JWT Authentication

| Component | Implementation | File |
|-----------|---------------|------|
| **JWKS Fetch** | Async with 24h cache | `backend/api/clerk_auth.py:69-84` |
| **Token Validation** | PyJWT RS256 | `backend/api/clerk_auth.py:146-178` |
| **Public Paths** | O(1) frozenset lookup | `backend/api/clerk_auth.py:19-31` |
| **Test Token** | HMAC comparison (dev only) | `backend/api/clerk_auth.py:119-124` |
| **API Key** | Header fallback | `backend/api/clerk_auth.py:127-134` |

### 6.2 Authorization Flow

```
Request → Public Path Check → OPTIONS Bypass → Test Token → API Key → Clerk JWT
              ↓ (no)            ↓ (yes)          ↓ (valid)     ↓ (valid)    ↓ (valid)
            Continue         Continue         Continue      Continue    Inject user_id
```

### 6.3 RBAC Status

| Feature | Status | Implementation |
|---------|--------|---------------|
| Role definitions | ❌ Missing | No roles defined |
| Permission matrix | ❌ Missing | No granular permissions |
| Resource-level auth | ⚠️ Partial | `user_id` injected, not enforced |
| Admin routes | ✅ Yes | `/admin/*` prefix |
| API key scopes | ❌ Missing | Single API key, no scoping |

**Evidence Required**:
- [ ] Role-based access control documented
- [ ] Resource ownership enforced (campaign.user_id checks)
- [ ] Admin route authentication tested
- [ ] API key scope implementation

---

## 7. Backward Compatibility

### 7.1 API Stability Guarantee

| Commitment | Implementation | Verification |
|------------|---------------|--------------|
| No breaking changes in v1 | Semantic versioning | CI contract tests |
| 90-day deprecation notice | `Sunset` header | Middleware |
| Client version negotiation | `Accept-Version` | Request handler |
| Schema evolution | Pydantic v1/v2 compatible | Migration tests |

### 7.2 Breaking Change Detection

```bash
# Contract testing (to be implemented)
pytest tests/contract/ -v

# OpenAPI diff
npm install -g @apidevtools/swagger-cli
swagger-cli diff openapi.json openapi-prev.json
```

---

## 8. Automated Testing

### 8.1 Test Inventory

| Test Type | Count | Location | CI Integration | Status |
|-----------|-------|----------|---------------|--------|
| **Unit Tests** | ~135 | `backend/tests/test_*.py` | quality-gates.yml | ✅ Running |
| **Integration** | 12 | `tests/integration/` | integration-tests.yml | ✅ Running |
| **E2E** | 2 | `tests/e2e/` | ⚠️ Not running | ⚠️ Incomplete |
| **Load** | 3 | `tests/load/` | ⚠️ Skipped | ❌ Not running |
| **Architecture** | 5 | `tests/architecture/` | ci-cd.yml | ✅ Running |
| **Chaos** | 1 | `tests/chaos/` | ⚠️ Manual | ⚠️ Not automated |

### 8.2 Test Commands

```bash
# Unit tests (fast, < 30s target)
py -3.12 -m pytest tests/ -m "unit" -x --tb=line -n auto

# Integration tests (requires PostgreSQL + Redis)
py -3.12 -m pytest tests/integration/ -v --timeout=300

# All tests with coverage
py -3.12 -m pytest tests/ --cov=backend --cov-report=xml --cov-fail-under=85

# Architecture governance tests
py -3.12 -m pytest tests/architecture/ -v --maxfail=1

# Load tests (requires running server)
locust -f tests/load/locustfile_advanced.py --headless -u 100 -r 10 --run-time 60s
```

### 8.3 Coverage Analysis

| Module | Target | Current (Claimed) | Status |
|--------|--------|-------------------|--------|
| `backend/api/` | 90% | ~35% (from README) | 🔴 Critical gap |
| `backend/services/` | 85% | ~35% | 🔴 Critical gap |
| `backend/models/` | 95% | ~60% | 🟡 Needs improvement |
| `backend/db/` | 90% | ~20% | 🔴 Critical gap |
| **Overall** | **85%** | **~35%** | **🔴 FAIL** |

**Evidence Required**:
- [ ] Actual coverage report: `coverage html`
- [ ] Coverage badge in README
- [ ] Uncovered code list with justification
- [ ] Plan to reach 85%

---

## 9. API Load Testing

### 9.1 Load Testing Infrastructure

| Component | File | Target | Status |
|-----------|------|--------|--------|
| **Locust** | `tests/load/locustfile_advanced.py` | 10k RPS claim | ⚠️ Not run in CI |
| **Cache Stampede** | `tests/load/test_cache_stampede.py` | Stampede prevention | ✅ In CI |
| **k6** | Not implemented | Modern alternative | ❌ Missing |
| **Artillery** | Not implemented | Scenario-based | ❌ Missing |

### 9.2 Performance Targets

| Metric | Target | Current Claim | Evidence |
|--------|--------|---------------|----------|
| **p95 Latency** | < 100ms | ~12-18ms | ⚠️ Single pod tests |
| **Throughput** | 10,000 RPS | ~4,800 RPS (6 pods) | ⚠️ Not sustained |
| **Error Rate** | < 0.1% | 0% | ✅ Verified |
| **Concurrent Users** | 50,000 | Not tested | ❌ Missing |

### 9.3 Load Test Execution

```bash
# Start server
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000

# Run load test (baseline)
locust -f tests/load/locustfile_advanced.py \
  --host http://localhost:8000 \
  --headless \
  -u 100 \
  -r 10 \
  --run-time 60s \
  --csv=baseline_load

# Run with full stack (Redis + PostgreSQL)
docker-compose up -d
locust -f tests/load/locustfile_advanced.py \
  --host http://localhost:8000 \
  --headless \
  -u 1000 \
  -r 100 \
  --run-time 300s \
  --csv=production_load
```

### 9.4 CI Integration Plan

```yaml
# .github/workflows/load-tests.yml (TO BE CREATED)
name: Load Tests
on:
  schedule:
    - cron: '0 2 * * 1'  # Weekly
jobs:
  load-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Start services
        run: docker-compose up -d
      - name: Run load test
        run: |
          pip install locust
          locust -f tests/load/locustfile_advanced.py --headless -u 100 -r 10 --run-time 60s
      - name: Upload results
        uses: actions/upload-artifact@v4
        with:
          name: load-test-results
          path: load_test_results/
```

---

## 10. Evidence Collection

### 10.1 Required Artifacts

| Evidence | Command/Location | Target Format |
|----------|-----------------|---------------|
| **Coverage Report** | `pytest --cov=backend --cov-report=html` | HTML badge ≥ 85% |
| **Test Results** | `pytest -v --tb=short` | JUnit XML |
| **Load Test Results** | Locust CSV + charts | JSON + PNG |
| **API Contract** | `/openapi.json` | OpenAPI 3.0 |
| **Dependency Scan** | `pip-audit` / `safety check` | SARIF |
| **Health Check Log** | `/health/ready` response | JSON log |
| **Migration Status** | `alembic current` | Text |

### 10.2 Evidence Storage

- `/docs/evidence/backend/` - Static documentation
- CI artifacts (GitHub Actions) - Build-time evidence
- Render dashboard - Runtime metrics

---

## 11. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| API Completeness | 15% | 70 | 95% | 🟡 |
| Test Coverage | 25% | 35 | 85% | 🔴 |
| Performance | 20% | 60 | 90% | 🟡 |
| Documentation | 10% | 50 | 80% | 🟡 |
| Health/Fallbacks | 15% | 70 | 90% | 🟡 |
| Security | 15% | 75 | 95% | 🟡 |
| **TOTAL** | 100% | **55** | **85%** | **🔴** |

**Pass Threshold**: 85%

---

## 12. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| B-001 | Implement repository pattern for all entities | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| B-002 | Achieve 85% test coverage | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| B-003 | Run and document 10k RPS load test | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| B-004 | Add circuit breakers for all external deps | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| B-005 | Implement RBAC with resource ownership | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| B-006 | Add contract tests (Pact) | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| B-007 | Document all 92 endpoints | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| B-008 | Add k6 load testing in CI | <OWNER> | P2 | <DATE> | 🔴 Not Started |

---

## 13. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Backend Lead | | | |
| QA Engineer | | | |
| SRE/Platform | | | |
| Security Reviewer | | | |
| Product Owner | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 1 month>
