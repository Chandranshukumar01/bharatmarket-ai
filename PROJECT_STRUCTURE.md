# BharatMarket AI Project Structure

**Last Updated:** March 30, 2026  
**Version:** 1.0.3

---

## Core Modules

| Module Directory | Purpose | Dependencies | Status |
|------------------|---------|--------------|--------|
| `backend/api/` | FastAPI route handlers (90+ endpoints), middleware | `backend/services/`, `backend/models/`, `backend/utils/` | Stable |
| `backend/services/` | 57+ services: campaigns, predictions, analytics, ML | `backend/db/`, `backend/models/`, `backend/utils/` | Active |
| `backend/models/` | SQLAlchemy ORM models, Pydantic schemas (24 tables) | `backend/db/` | Stable |
| `backend/db/` | Database connection, session management | `config/settings.py` | Stable |
| `backend/utils/` | Helper functions, async utils, custom loggers | *Minimal external* | Stable |
| `backend/di/` | Dependency injection container, deferred registration | `backend/services/` | Stable |
| `frontend/next-app/` | Next.js 16 React frontend, user dashboard | `backend/api/` (via REST API) | Stable |
| `scripts/` | Utility scripts: DB init, seeding, monitoring, arch-lint | `backend/` modules | Stable |
| `tests/` | Pytest test suite: 1700+ tests | All `backend/` modules | Comprehensive |
| `config/` | Environment config, logging setup, constants | None | Stable |
| `docs/` | Architecture, APIs, deployment guides | None | Thoroughly documented |
| `migrations/` | Alembic database migrations | `backend/models/` | Current |

---

## Key Entry Points

- **Backend API:** `backend/api/main.py`
- **Frontend App:** `frontend/next-app/`
- **Testing:** `tests/conftest.py`
- **DI Container:** `backend/di/container.py`
- **Arch Linting:** `scripts/arch-lint.py`

---

## State Analysis (March 2026)

- **Backend:** Well-structured FastAPI with logical module separation
- **Testing:** 1700+ tests covering unit, integration, architecture, chaos
- **Performance:** Optimized for 70% faster test startup (421s → ~60s)
- **Concurrency:** Hardened AsyncSingleflight, BatchProcessor, semantic caching
- **Scale:** ~9000+ lines of backend service code
- **Status:** Production-deployed, seeking pilot customers
