# 02 — DIRECTORY MAP (Source of Truth)

> **Version**: 1.0.0  
> **Last Updated**: 2026-04-16  
> **Status**: 🔒 LOCKED — Any new file/folder MUST be approved  

---

## Root Directory

```
bharatmarket-ai/                    # Project root
├── apps/                           # Application source code
│   ├── backend/                    # FastAPI backend (Python 3.12)
│   └── cache/                      # Shared cache directory
├── frontend/                       # Frontend applications
│   └── next-app/                   # Next.js 16 application
├── tests/                          # Primary test suite
├── memory/                         # 🔒 Memory Bank (this directory)
├── docs/                           # Technical documentation (39 files)
├── scripts/                        # Utility & DevOps scripts (63 files)
├── migrations/                     # Alembic DB migrations
├── config/                         # Runtime configuration files
├── data/                           # Development data directory
├── k8s/                            # Kubernetes manifests
├── deploy/                         # Deployment configurations
├── infrastructure/                 # Infrastructure scripts
├── monitoring/                     # Reliability modules
├── examples/                       # Example code/usage
├── logs/                           # Application log files
├── .github/                        # GitHub Actions workflows
└── [config files]                  # Various root-level configs
```

---

## Backend Directory (`apps/backend/`)

```
apps/backend/
├── __init__.py                     # Backend package init
├── gunicorn.conf.py                # Gunicorn production config
│
├── api/                            # 🔵 API Layer (HTTP Interface)
│   ├── __init__.py
│   ├── main.py                     # ⭐ FastAPI app entry (904 lines)
│   ├── dependencies.py             # ⭐ DI factories & auth deps (369 lines)
│   ├── clerk_auth.py               # Clerk JWT middleware
│   ├── middleware.py               # Core middleware (Body/Rate/CDN)
│   ├── security_middleware.py      # Security middleware stack
│   ├── body_buffer_middleware.py   # Request body buffering
│   ├── lifespan.py                 # App lifespan (alternative)
│   ├── versioning.py               # API version utilities
│   ├── admin.py                    # Admin panel routes
│   ├── competitive.py              # Competitive intel routes
│   ├── demo.py                     # Demo/sandbox routes
│   ├── prompt_analytics.py         # Prompt analytics routes
│   │
│   ├── middleware/                  # 🔵 Consolidated Middleware
│   │   └── consolidated/
│   │       ├── usage_tracker.py    # Usage tracking
│   │       ├── audit_logging.py    # Audit log middleware
│   │       └── metrics_auth.py     # Metrics authentication
│   │
│   └── routes/                     # 🔵 API Route Modules
│       ├── campaigns/              # Campaign CRUD + generation
│       ├── developer/              # Developer tools
│       ├── analytics.py            # Analytics endpoints
│       ├── attribution.py          # Attribution endpoints
│       ├── budget.py               # Budget endpoints
│       ├── emails.py               # Email endpoints
│       ├── evaluation.py           # AI evaluation
│       ├── forecasting.py          # Forecasting endpoints
│       ├── history.py              # Campaign history
│       ├── optimization.py         # Optimization endpoints
│       ├── pdf.py                  # PDF export
│       ├── predictions.py          # Prediction endpoints
│       ├── privacy.py              # DPDP privacy endpoints
│       ├── search.py               # Semantic search
│       ├── segments.py             # Customer segments
│       ├── webhooks.py             # Webhook management
│       └── validators.py           # Request validators
│
├── domain/                         # 🟢 Domain Layer (Business Logic)
│   ├── __init__.py
│   ├── validators.py               # Core business validators
│   ├── ai/                         # AI/ML domain
│   │   ├── vector_store/           # ChromaDB integration
│   │   ├── search.py               # Semantic search service
│   │   ├── intelligence_engine.py  # Intelligence engine
│   │   ├── graphrag.py             # Graph RAG
│   │   └── embeddings.py           # Embedding services
│   ├── analytics/                  # Analytics domain
│   │   ├── auto_optimizer.py       # Campaign auto-optimization
│   │   └── competitive.py          # Competitive intelligence
│   ├── campaign/                   # Campaign domain
│   ├── common/                     # Shared domain types
│   ├── communication/              # Email/WhatsApp/Webhook
│   ├── optimization/               # Budget optimization
│   ├── prediction/                 # Demand forecasting
│   └── privacy/                    # DPDP compliance
│
├── core/                           # 🟡 Core Layer (Cross-cutting)
│   ├── __init__.py                 # Exports validators
│   ├── clients.py                  # DB client factories
│   ├── config/                     # Configuration
│   │   ├── settings.py             # ⭐ Pydantic Settings (409 lines)
│   │   ├── logging_config.py       # Structured logging
│   │   ├── cities.yaml             # City configuration data
│   │   └── festivals.yaml          # Festival configuration data
│   ├── common/                     # Shared utilities
│   │   ├── batch_processor.py      # Batch processing worker
│   │   └── self_healing.py         # Self-healing monitor
│   ├── db/                         # Database layer
│   │   ├── models.py               # SQLAlchemy ORM models (Base)
│   │   └── repositories/           # Repository pattern
│   ├── security/                   # Auth & secrets
│   │   └── secrets.py              # Secrets management
│   ├── observability/              # Error tracking
│   │   └── glitchtip_config.py     # GlitchTip/Sentry setup
│   ├── cache/                      # Cache subsystem
│   └── persistence/                # Repository implementations
│
├── infrastructure/                 # 🔴 Infrastructure Layer (Adapters)
│   ├── __init__.py                 # Exports factory functions
│   ├── neo4j_client.py             # Neo4j driver factory
│   ├── redis_client.py             # Redis client factory
│   ├── redis_instrumented.py       # Instrumented Redis
│   ├── db_client.py                # PostgreSQL pool factory
│   └── circuit_breaker.py          # Circuit breaker impl
│
├── services/                       # ⚠️ LEGACY Layer (Needs Refactoring)
│   ├── [76 files]                  # Mixed concerns — see note below
│   └── optimization/               # Optimization sub-services
│
├── di/                             # 🟣 Dependency Injection
│   ├── container.py                # ⭐ ServiceContainer (388 lines)
│   └── registry.py                 # Service registry
│
├── utils/                          # 🔧 Utility Layer
│   ├── async_singleflight.py       # Anti-stampede coalescing
│   ├── circuit_breaker.py          # App-level circuit breaker
│   ├── governance.py               # Governance utilities
│   ├── supervisor.py               # Task supervisor
│   ├── task_manager.py             # Background task manager
│   ├── rate_limiter.py             # Rate limiter utility
│   ├── event_loop_monitor.py       # Event loop health
│   └── thread_pool_monitor.py      # Thread pool monitoring
│
├── middleware/                     # Legacy middleware
│   ├── audit_logging.py
│   ├── cloudflare_2026.py
│   └── usage_tracker.py
│
├── observability/                  # 📊 Observability Stack
│   ├── auto_instrumentation.py     # OpenTelemetry auto-instrumentation
│   ├── metrics.py                  # Prometheus metrics
│   ├── middleware.py               # RequestID + Logging middleware
│   ├── tracing.py                  # Distributed tracing
│   └── profiling.py                # pprof endpoints
│
├── models/                         # 📋 Data Models
│   ├── schemas.py                  # Pydantic schemas
│   ├── config_schemas.py           # Config validation
│   ├── langgraph_workflow.py       # LangGraph workflow setup
│   ├── segmentation.py             # Segmentation models
│   └── campaign/                   # Campaign workflow models
│
├── quality_control/                # ✅ Quality System
│   ├── control_plane.py            # QC control plane
│   ├── deployment.py               # Deployment quality gates
│   ├── metrics.py                  # Quality metrics
│   ├── feedback/                   # User feedback
│   ├── human_in_loop/              # Human review gates
│   ├── policies/                   # Quality policies
│   └── validation/                 # Validation rules
│
├── security/                       # 🔐 Security
│   └── secrets.py                  # Secret rotation
│
├── cache/                          # 💾 Local Cache
│   └── l3_cache.db                 # SQLite L3 prediction cache
│
├── db/                             # 🗄️ Database Session
│   ├── session_app_scoped.py       # ⭐ CURRENT: Engine factory
│   ├── session_routing.py          # Read/Write routing
│   ├── session_unified.py          # ⚠️ DEPRECATED
│   ├── session_v2.py               # ⚠️ DEPRECATED
│   └── repositories/               # Data access layer
│
├── decorators/                     # 🎨 Decorators
│   └── cache.py                    # Cache decorator
│
└── tests/                          # 🧪 Inner Backend Tests
    ├── [13 subdirectories]          # Mirrors backend structure
    └── [test files]                 # Component-level tests
```

---

## Test Directory (`tests/`)

```
tests/                              # Primary test suite
├── conftest.py                     # ⭐ Root fixtures (47 lines, modular import)
├── README.md                       # Test documentation
├── TESTING.md                      # Test guide
├── factories.py                    # Test data factories
├── fakes.py                        # Fake service implementations
├── isolation_validator.py          # Test isolation checker
├── locustfile.py                   # Load test definition
│
├── fixtures/                       # 📦 Modular Test Fixtures
│   ├── pytest_hooks.py             # Pytest hook overrides
│   ├── environment.py              # ⭐ Env setup (20KB)
│   ├── database.py                 # DB fixture modules
│   ├── factories.py                # Factory fixtures
│   ├── mocks.py                    # Mock fixtures
│   ├── di_container.py             # DI container fixtures
│   ├── http_client.py              # TestClient fixtures
│   ├── infrastructure.py           # Infrastructure fixtures (34KB)
│   └── [special fixtures]          # Edge cases, failures, etc.
│
├── unit/                           # Unit tests
├── api/                            # API integration tests
├── architecture/                   # Architectural guard tests
├── integration/                    # Integration tests
├── e2e/                            # End-to-end tests
├── services/                       # Service-level tests
├── chaos/                          # Chaos engineering tests
├── chaos_lite/                     # Lightweight chaos tests
├── performance/                    # Performance benchmarks
├── resilience/                     # Resilience tests
├── smoke/                          # Smoke tests
├── contracts/                      # Contract tests
├── invariants/                     # Invariant tests
├── degradation/                    # Degradation tests
├── production/                     # Production validation
├── regression/                     # Regression tests
├── validation/                     # Validation tests
├── load/                           # Load tests
├── db/                             # Database tests
├── infrastructure/                 # Infrastructure tests
│
└── [100+ test_*.py files]          # Root-level test files (legacy)
```

---

## Frontend Directory (`frontend/next-app/`)

```
frontend/next-app/
├── package.json                    # Dependencies (Next.js 16, React 19)
├── next.config.ts                  # Next.js config
├── tsconfig.json                   # TypeScript config
├── postcss.config.mjs              # PostCSS (Tailwind)
├── eslint.config.mjs               # ESLint rules
├── playwright.config.ts            # E2E test config
├── components.json                 # Shadcn UI config
│
├── src/
│   ├── middleware.ts               # Clerk auth middleware
│   ├── app/                        # App Router pages
│   │   ├── layout.tsx              # Root layout
│   │   ├── page.tsx                # Landing page
│   │   ├── globals.css             # Global Tailwind styles
│   │   ├── error.tsx               # Error boundary
│   │   ├── not-found.tsx           # 404 page
│   │   ├── (dashboard)/            # Protected dashboard group
│   │   ├── api/                    # API routes (Next.js)
│   │   ├── sign-in/                # Authentication pages
│   │   └── sign-up/
│   │
│   ├── components/                 # React Components
│   │   ├── ui/                     # Shadcn UI primitives (button, card, etc.)
│   │   ├── dashboard/              # Dashboard widgets
│   │   ├── campaigns/              # Campaign management UI
│   │   ├── analytics/              # Charts & analytics
│   │   ├── layout/                 # App shell, navigation
│   │   ├── integrations/           # Third-party integrations
│   │   ├── notifications/          # Notification system
│   │   └── export/                 # Data export UI
│   │
│   ├── hooks/                      # Custom React hooks
│   ├── lib/                        # Utilities (API client, formatters)
│   ├── stores/                     # Zustand state stores
│   └── styles/                     # Additional CSS
│
├── public/                         # Static assets
└── e2e/                            # Playwright E2E tests
```

---

## ⚠️ Chaos Zones (Known Structural Issues)

### 1. Root-Level Debris (160+ files at project root)
The project root contains **massive debris** from previous AI sessions:
- `~20` temporary Python scripts (`fix_*.py`, `diagnose_*.py`, `verify_*.py`, etc.)
- `~15` text/log dump files (`failures.txt`, `pytest_out.txt` - 2.4MB!, etc.)
- `~10` JSON coverage/baseline files
- `~5` redundant status report markdown files
- `~3` backup directories (`backend_backup/`, `cache_backup/`)

**ACTION NEEDED**: These should be cleaned up in a stabilization phase.

### 2. Services Directory (76 files, mixed concerns)
`apps/backend/services/` is a dumping ground. Files should be migrated to:
- `domain/` (business services)
- `infrastructure/` (database/cache services)
- `core/` (shared utilities)

### 3. Duplicate Test Files
Tests exist in BOTH `tests/` (root) and `apps/backend/tests/` (inner). Some test files exist at the root of `tests/` and should be organized into subdirectories.

### 4. Legacy Session Modules
Multiple session factory files exist (only `session_app_scoped.py` is current):
- `db/session_unified.py` → DEPRECATED
- `db/session_v2.py` → DEPRECATED

---

## File Creation Rules

```
NEW backend service?     → apps/backend/domain/<bounded-context>/
NEW API endpoint?        → apps/backend/api/routes/
NEW middleware?           → apps/backend/api/middleware/
NEW infrastructure?      → apps/backend/infrastructure/
NEW test?                → tests/<category>/test_<module>.py
NEW component?           → frontend/next-app/src/components/<area>/
NEW page?                → frontend/next-app/src/app/<route>/page.tsx
NEW documentation?       → docs/
NEW script?              → scripts/
NEW memory file?         → memory/ (requires approval)
```

---

*If a file doesn't fit this map, STOP and ask for guidance. Never create ad-hoc directories.*
