# BharatMarket AI Project Structure

## Core Modules

| Module Directory | Purpose | Dependencies | Status |
|------------------|---------|--------------|--------|
| `backend/api/` | FastAPI route handlers, dependencies, and middleware | `backend/services/`, `backend/models/`, `backend/utils/` | Stable |
| `backend/services/` | Core business logic, ML integrations, external API clients | `backend/db/`, `backend/models/`, `backend/utils/` | Active dev (some complex mocking) |
| `backend/models/` | SQLAlchemy ORM models and Pydantic schemas | `backend/db/` | Stable |
| `backend/db/` | Database connection, session management | `config/settings.py` | Stable |
| `backend/utils/` | Helper functions, async specific utils, custom loggers | *Minimal external* | Stable |
| `frontend/next-app/` | Next.js React frontend, user dashboard | `backend/api/` (via REST API) | Needs verification |
| `scripts/` | Utility scripts for DB initialization, seeding, monitoring | `backend/` modules | Variety of tools |
| `tests/` | Pytest test suite, integration tests, E2E scenarios | All `backend/` modules | 1700+ tests |
| `config/` | Environment config, logging setup, constants | None | Stable |
| `docs/` | Architecture, APIs, deployment guides | None | Thoroughly documented |

## Key Entry Points
- **Backend API**: `backend/api/main.py`
- **Frontend App**: `frontend/next-app/`
- **Testing**: `tests/conftest.py`

## State Analysis (2026-03-23)
- The backend is well-structured using FastAPI and split into logical modules.
- The project has extensive testing mapping to Phase 2 and Phase 3 goals, with over 1700 tests.
- Performance and stability are major focal points (caching, singleflight coalescing implemented).
- Primary current challenge is likely isolated bugs in complex database ORM interactions or distributed load handling, given the 9000+ line scale.
