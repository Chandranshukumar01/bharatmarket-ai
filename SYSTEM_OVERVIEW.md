# SYSTEM_OVERVIEW.md

## Project Name: BharatMarket AI

**Last Updated:** March 30, 2026  
**Version:** 1.0.3

---

## 1. Core Modules

| Module | Path | Purpose | Status |
|--------|------|---------|--------|
| **API Layer** | `backend/api/` | FastAPI routing, middleware, 90+ endpoints | Stable |
| **Business Logic** | `backend/services/` | 57+ services: campaigns, predictions, analytics | Active |
| **Data Layer** | `backend/db/`, `backend/models/` | SQLAlchemy ORM models, Pydantic schemas (24 tables) | Stable |
| **Agent Layer** | `backend/services/` | LangGraph workflows, ML integrations | Stable |
| **Pipelines** | `backend/services/background_tasks.py` | Background processing, batch jobs | Stable |
| **External Services** | `backend/services/clients.py` | Redis, Neo4j, ChromaDB, Clerk | Stable |

## 2. Flow (VERY IMPORTANT)

```
User Request (Next.js) → FastAPI Gateway (Middleware execution) → Route Handler → Business Service (Validation, Cache Check, Logic) → Agent/External API/DB (PostgreSQL/Redis/Neo4j) → Response formatted to User
```

**Middleware Stack (Execution Order):**
1. SecurityHeaders (0ms)
2. BodySizeLimit (0ms)
3. CORS
4. UsageTracker (async)
5. RateLimit (Redis)
6. ClerkAuth / API Key
7. AuditLog (async)

## 3. Key Dependencies

- **AnyIO**: Core for structured concurrency, task groups, and reliable cross-backend async primitives.
- **Redis (Cache & Concurrency)**: Heavily used for LRU cache, rate limiting, and distributed state.
- **Vector DB (ChromaDB)**: Core to similarity searches and RAG pipelines.
- **LLM**: Gemini API or similar for campaign generation.

## 4. Concurrency & Coalescing Strategy (2026 Standard)

- **AsyncSingleflight**: Prevents cache stampedes and redundant API calls by coalescing concurrent "bursts" of identical requests into a single execution.
- **BatchProcessor**: High-throughput asynchronous batching using AnyIO Task Groups and Semaphores for concurrent worker control.
- **Semantic Coalescing**: `PredictionCache` uses regex-based canonicalization to merge semantically similar requests (e.g., "Diwali" vs "Diwali in") at the Singleflight layer.

## 5. Stable Modules (Internal Freeze Zone)

- **`backend/utils/async_singleflight.py`**: Hardened, generation-aware coalescing.
- **`backend/services/batch_processor.py`**: Asynchronous task-group based batching.
- **`backend/services/prediction_cache.py`**: Refined semantic caching.
- **`backend/db/`**: Core connection pooling and session management.

## 6. API Route Structure (90+ Endpoints)

| Category | Routes | Count |
|----------|--------|-------|
| Campaigns | `/campaigns/*` | 8+ endpoints |
| Analytics | `/analytics/*` | 6+ endpoints |
| Predictions | `/predictions/*`, `/forecasting/*` | 4+ endpoints |
| Segments | `/segments/*` | 3+ endpoints |
| Optimization | `/optimization/*`, `/budget/*` | 4+ endpoints |
| Attribution | `/attribution/*` | 3+ endpoints |
| Search | `/search/*` | 3+ endpoints |
| Privacy/GDPR | `/privacy/*` | 4+ endpoints |
| Developer | `/developer/*` | 6+ endpoints |
| Webhooks | `/webhooks/*` | 4+ endpoints |
| Admin | `/admin/*` | 5+ endpoints |
| Health | `/health/*` | 2 endpoints |

## 7. Performance Characteristics

| Metric | Value | Notes |
|--------|-------|-------|
| Test Count | 1700+ | Architecture, unit, integration, E2E |
| Test Startup | ~60s | 70% faster (was 421s) |
| P99 Latency | ~45ms | Campaign generation (cached) |
| Segment Inference | <10ms | K-Means RFM |
| Cache Hit Rate | ~92% | 4-tier caching |
| Throughput | ~500 req/s | Single instance, 4 workers |

## 8. Development Notes

- **Python Version:** 3.12.10 (required)
- **Test Command:** `TEST_MODE=true py -3.12 -m pytest tests/`
- **Pre-commit:** `arch-lint.py` enforces patterns
- **CI/CD:** GitHub Actions with architecture compliance

## 9. Related Documentation

- [Architecture Details](ARCHITECTURE.md)
- [API Reference](API_REFERENCE.md)
- [Performance Optimization](PERFORMANCE_OPTIMIZATION.md)
- [Test Architecture](TEST_ARCHITECTURE.md)
