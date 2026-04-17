# 01 — ARCHITECTURE (Locked Blueprint)

> **Version**: 1.0.0  
> **Last Updated**: 2026-04-16  
> **Status**: 🔒 LOCKED — Derived from actual codebase analysis  

---

## System Overview

BharatMarket AI is a hyperlocal marketing intelligence platform for Indian Tier 2/3 SMBs. It uses agentic AI to generate culturally-aware, multi-language marketing campaigns.

```
┌─────────────────────────────────────────────────────────┐
│                    CLIENT LAYER                          │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │  Next.js 16  │  │  WhatsApp    │  │  Mobile App  │   │
│  │  Dashboard   │  │  Webhook     │  │  (Future)    │   │
│  └──────┬──────┘  └──────┬───────┘  └──────┬───────┘   │
└─────────┼────────────────┼─────────────────┼───────────┘
          └────────────────┴─────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│               API GATEWAY (FastAPI)                      │
│  Middleware Stack (ordered by speed):                     │
│  1. SecurityHeaders → 2. CloudflareCDN → 3. Prometheus  │
│  4. RequestID → 5. Logging → 6. BodyBuffer              │
│  7. UsageTracker → 8. RateLimit → 9. ClerkAuth          │
│  10. MetricsAuth → 11. Timeout → 12. CORS               │
│                                                          │
│  Health endpoints bypass ALL middleware (mounted before)  │
│  Debug endpoints gated behind is_production check        │
└──────────────────────────┬──────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│  PostgreSQL  │  │    Redis     │  │   Neo4j      │
│  15 (Primary)│  │  7 (Cache)   │  │  5.15 (Graph)│
│  ACID Store  │  │  Sessions    │  │  Attribution │
│  17 tables   │  │  Rate Limit  │  │  Optional    │
└──────────────┘  └──────────────┘  └──────────────┘
                  ┌──────────────┐  ┌──────────────┐
                  │  ChromaDB    │  │   SQLite     │
                  │  Vectors     │  │  L3 Cache    │
                  │  Semantic    │  │  Predictions │
                  └──────────────┘  └──────────────┘
```

---

## Layer Architecture (apps/backend/)

### 1. API Layer (`api/`)
Entry point for all HTTP requests. Contains routers, middleware, and dependencies.

| File | Purpose |
|------|---------|
| `main.py` | FastAPI app creation, lifespan, middleware stack, router mounting |
| `dependencies.py` | DI factories, `get_current_user()`, `get_current_business()`, singleton reset |
| `clerk_auth.py` | Clerk authentication middleware |
| `middleware.py` | BodyBuffer, RateLimit, CloudflareCache middleware |
| `security_middleware.py` | SecurityHeaders, AdversarialShield, SemanticFirewall |
| `lifespan.py` | App lifespan manager (alternative) |
| `versioning.py` | API versioning utilities |
| `admin.py` | Admin panel endpoints |
| `competitive.py` | Competitive intelligence endpoints |
| `demo.py` | Demo/sandbox endpoints |
| `prompt_analytics.py` | Prompt optimization analytics |

**Routes (`api/routes/`):**
| Route Module | Prefix | Purpose |
|-------------|--------|---------|
| `campaigns/` | `/api/v1/campaigns` | Campaign generation (LangGraph) |
| `predictions.py` | `/api/v1/predictions` | Festival demand predictions |
| `forecasting.py` | `/api/v1/forecasting` | Time-series forecasting |
| `analytics.py` | `/api/v1/analytics` | Business analytics & metrics |
| `segments.py` | `/api/v1/segments` | Customer segmentation |
| `search.py` | `/api/v1/search` | Semantic search |
| `webhooks.py` | `/api/v1/webhooks` | Webhook management |
| `emails.py` | `/api/v1/emails` | Email service |
| `pdf.py` | `/api/v1/pdf` | PDF report generation |
| `budget.py` | `/api/v1/budget` | Budget management |
| `evaluation.py` | `/api/v1/evaluation` | AI model evaluation |
| `optimization.py` | `/api/v1/optimization` | Campaign optimization |
| `attribution.py` | `/api/v1/attribution` | Multi-touch attribution |
| `history.py` | `/api/v1/history` | Campaign history |
| `privacy.py` | `/api/v1/privacy` | DPDP compliance & data rights |
| `developer/` | `/developer` | Developer tools & SDK |

---

### 2. Domain Layer (`domain/`)
Business logic organized by domain bounded contexts.

| Package | Purpose |
|---------|---------|
| `domain/ai/` | AI/LLM integrations, vector store, search, intelligence engine |
| `domain/analytics/` | Auto-optimizer, competitive intelligence, forecasting |
| `domain/campaign/` | Campaign generation workflows, critics, templates |
| `domain/common/` | Shared domain types and utilities |
| `domain/communication/` | Email, WhatsApp, webhook services |
| `domain/optimization/` | Budget optimization, A/B testing |
| `domain/prediction/` | Demand prediction, LTV prediction |
| `domain/privacy/` | DPDP Act compliance, consent management |
| `domain/validators.py` | Business validation (city, festival, language, channels) |

---

### 3. Core Layer (`core/`)
Cross-cutting concerns shared across all layers.

| Package | Purpose |
|---------|---------|
| `core/__init__.py` | Exports validators from domain |
| `core/clients.py` | Database client factories (Redis, Neo4j, Postgres, ChromaDB) |
| `core/config/` | `settings.py` (Pydantic Settings), `logging_config.py`, YAML configs |
| `core/common/` | BatchProcessor, SelfHealing, Singleflight, etc. |
| `core/db/` | SQLAlchemy models (`Base`, all ORM models) |
| `core/security/` | Auth services, secrets management |
| `core/observability/` | GlitchTip config, error tracking |
| `core/cache/` | Multi-tier cache subsystem |
| `core/persistence/` | Repository pattern implementations |

---

### 4. Infrastructure Layer (`infrastructure/`)
Technical infrastructure adapters (no business logic).

| File | Purpose |
|------|---------|
| `__init__.py` | Exports: Neo4jDriverFactory, RedisClient, PostgresPool, CircuitBreaker |
| `neo4j_client.py` | Neo4j async driver factory |
| `redis_client.py` | Redis client factory with instrumentation |
| `redis_instrumented.py` | Redis with OpenTelemetry tracing |
| `db_client.py` | PostgreSQL async pool factory |
| `circuit_breaker.py` | Circuit breaker pattern implementation |

---

### 5. Services Layer (`services/`)
**WARNING: This is the largest and most chaotic layer (76 files).** Contains a mix of:
- Business services (should be in `domain/`)
- Infrastructure services (should be in `infrastructure/`)
- Legacy code that predates the domain-driven refactor

Key files:
| File | Purpose | True Layer |
|------|---------|-----------|
| `analytics_store.py` | Analytics persistence (53KB!) | domain/analytics |
| `auto_optimizer.py` | Auto campaign optimizer (37KB!) | domain/analytics |
| `competitive_intelligence.py` | Market intelligence (32KB) | domain/analytics |
| `persistence.py` | Campaign persistence (25KB) | core/persistence |
| `self_healing.py` | Self-healing infrastructure (24KB) | core/common |
| `timegpt_service.py` | TimeGPT forecasting (20KB) | domain/prediction |
| `prediction_cache.py` | Multi-tier prediction cache (15KB) | core/cache |
| `segmentation_service.py` | Customer segmentation (16KB) | domain/analytics |
| `cache_manager.py` | 4-tier cache manager (16KB) | core/cache |
| `db_models.py` | SQLAlchemy ORM models (28KB) | core/db |
| `consent_manager.py` | DPDP consent (16KB) | domain/privacy |

---

### 6. Supporting Layers

| Layer | Path | Purpose |
|-------|------|---------|
| Models | `models/` | Pydantic schemas, LangGraph workflows |
| Middleware | `middleware/` | Audit logging, usage tracking, CDN |
| Observability | `observability/` | Metrics, tracing, auto-instrumentation, profiling |
| DI | `di/` | ServiceContainer, registry |
| Utils | `utils/` | Singleflight, circuit breaker, governance, supervisor, task manager |
| Security | `security/` | Secrets management |
| Cache | `cache/` | L3 SQLite cache |
| Quality Control | `quality_control/` | Control plane, deployment, policies, validation |
| Decorators | `decorators/` | Cache decorator |
| DB | `db/` | Session factories, repositories |

---

## Dependency Injection Architecture

```
ServiceContainer (di/container.py)
├── Thread-safe via threading.RLock
├── Async-safe via asyncio.Lock
├── register(key, factory, singleton=True)
├── get(key, scope="app"|"transient")
├── get_async(key) — for async factories
├── reset() — for test isolation
└── Global accessor: get_container()

Factory Pattern (api/dependencies.py)
├── get_vector_store() → ChromaDB via container
├── get_neo4j_driver_cached() → Neo4j via infrastructure factory
├── get_search_service() → SemanticSearch (vector + embedding)
├── get_graph_service() → GraphService (Neo4j)
├── get_current_user() → From Clerk middleware
├── get_current_business() → From request header
└── reset_singletons() → Test cleanup
```

---

## Database Session Architecture

```
PRODUCTION PATTERN (2026 Final):
  app.state.engine ← Created in lifespan()
  └── create_engine_from_settings() from db/session_app_scoped.py

LEGACY (still present, migration in progress):
  db/session_unified.py  ← DEPRECATED
  db/session_v2.py       ← DEPRECATED  
  db/session_routing.py  ← Read/Write routing layer
```

---

## Caching Architecture (4-Tier)

```
L1: Python LRU (in-memory)     — 5 min TTL — Model objects
L2: Redis                       — 1-24 hrs  — API responses, sessions
L3: SQLite (cache/l3_cache.db)  — 24 hrs    — Prediction results
L4: Cloudflare CDN              — 1 week    — Static assets, edge
```

---

## Resilience Patterns (Implemented)

| Pattern | Location | Status |
|---------|----------|--------|
| Circuit Breaker | `infrastructure/circuit_breaker.py`, `utils/circuit_breaker.py` | ✅ Active |
| Retry with Backoff | `tenacity` + `backoff` libraries | ✅ Active |
| Graceful Degradation | Multiple services with fallbacks | ✅ Active |
| Health Checks | `/health/live`, `/health/ready` | ✅ Active |
| AsyncSingleflight | `utils/async_singleflight.py` | ✅ Active |
| BatchProcessor | `services/batch_processor.py` | ✅ Active |
| Self-Healing | `services/self_healing.py` | ✅ Active |
| Rate Limiting | Redis-backed sliding window | ✅ Active |
| Timeout Middleware | Pure ASGI, 60s default | ✅ Active |

---

## Frontend Architecture (frontend/next-app/)

```
src/
├── app/                      # Next.js App Router
│   ├── (dashboard)/          # Dashboard route group
│   ├── api/                  # API route handlers
│   ├── sign-in/              # Clerk sign-in page
│   ├── sign-up/              # Clerk sign-up page
│   ├── layout.tsx            # Root layout
│   ├── page.tsx              # Landing page
│   ├── globals.css           # Global styles (Tailwind)
│   ├── error.tsx             # Error boundary
│   └── not-found.tsx         # 404 page
├── components/               # React components
│   ├── ui/                   # Shadcn UI primitives
│   ├── dashboard/            # Dashboard widgets
│   ├── campaigns/            # Campaign UI
│   ├── analytics/            # Analytics charts
│   ├── layout/               # Navigation, sidebar
│   ├── integrations/         # Third-party integrations
│   ├── notifications/        # Notification system
│   └── export/               # Data export
├── hooks/                    # Custom React hooks
├── lib/                      # Utility functions, API client
├── stores/                   # Zustand state stores
├── styles/                   # Additional styles
└── middleware.ts             # Clerk auth middleware
```

---

## Key Data Flow: Campaign Generation

```
1. POST /api/v1/campaigns/generate
2. → ClerkAuth middleware validates JWT
3. → RateLimit middleware checks Redis
4. → campaigns router validates Pydantic model
5. → LangGraph workflow orchestrates:
   a. Template selection (PostgreSQL)
   b. AI generation (Gemini via LangChain)
   c. Cultural validation (IndicBERT scoring)
   d. Quality gating (hallucination detection)
6. → Cache result in Redis (TTL 1hr)
7. → Return campaign templates
```

---

*This architecture is derived from real code analysis, not aspirational documentation.*
