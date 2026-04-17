# BharatMarket AI - Project Context

## ⚠️ MANDATORY: Memory Bank Protocol

> **BEFORE doing ANY work on this project, you MUST read all files in the `memory/` directory.**

The `memory/` directory is the **Single Source of Truth (SSOT)** for this project. It contains:

| File | Purpose |
|------|---------|
| `memory/00_SYSTEM_RULES.md` | Absolute constraints, tech stack lock, forbidden patterns |
| `memory/01_ARCHITECTURE.md` | System architecture derived from actual code analysis |
| `memory/02_DIRECTORY_MAP.md` | Where every file belongs — never create files outside this map |
| `memory/03_MASTER_CHECKLIST.md` | Project roadmap (Phase 1-6) with status tracking |
| `memory/04_ACTIVE_PHASE.md` | Current phase granular tasks — update after every task |

### The Agentic Loop (Mandatory for EVERY task):
1. **READ**: Read all `memory/` files (00 through 04)
2. **PLAN**: Output 3 bullet points of exactly what files you will touch
3. **EXECUTE**: Write code, run tests, verify against `01_ARCHITECTURE.md`
4. **UPDATE**: Check off completed items in `04_ACTIVE_PHASE.md`

### Critical Rules:
- **Never** invent new directories or architectural patterns not in the memory bank
- **Never** declare a task "done" without running the relevant tests
- If code conflicts with the memory bank, **STOP** and report the conflict
- If a phase is complete, update `03_MASTER_CHECKLIST.md` and generate next phase tasks

---

BharatMarket AI is an industrial-grade hyperlocal marketing intelligence platform designed for Indian SMBs. It leverages agentic AI to generate culturally-aware, multi-language marketing campaigns with high performance and scalability.

## 🏗️ Architecture Overview

- **Backend**: FastAPI (Python 3.12) with Pydantic, SQLAlchemy, and LangGraph for AI workflows.
- **Frontend**: Next.js 16 (React 19) with Tailwind CSS, Clerk Auth, and Shadcn UI.
- **Data Layers**:
  - **PostgreSQL 15**: Primary ACID-compliant relational store.
  - **Redis 7**: L2 Cache, sessions, rate-limiting, and task queues.
  - **Neo4j 5**: Graph database for multi-touch campaign attribution.
  - **ChromaDB**: Vector database for semantic campaign search.
- **Caching**: 4-Tier strategy (L1 LRU, L2 Redis, L3 SQLite persistence, L4 CDN/Edge).
- **Resilience**: Circuit breakers, retries with backoff, graceful degradation, and structured concurrency via AnyIO.

## 🚀 Getting Started

### Prerequisites
- Python 3.12.10 (Recommended: use `py -3.12` on Windows)
- Node.js 18+
- PostgreSQL, Redis, Neo4j (local or Docker)

### Environment Setup
1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Configure required keys in `.env` (e.g., `GOOGLE_API_KEY`, `CLERK_SECRET_KEY`).

### Running the Project

#### Backend (FastAPI)
From the project root (ensure `apps` is in `PYTHONPATH`):
```bash
set PYTHONPATH=%PYTHONPATH%;%CD%\apps
py -3.12 -m uvicorn backend.api.main:app --reload --port 8000
```
Or use the shortcut from `apps/backend`:
```bash
cd apps/backend
py -3.12 -m uvicorn api.main:app --reload --port 8000
```

#### Frontend (Next.js)
```bash
cd frontend/next-app
npm install
npm run dev
```

#### Docker (Full Stack)
```bash
docker-compose up --build -d
```

## 🧪 Testing

The project uses `pytest` with specific optimizations for 70% faster startup.

- **Unit Tests**: `.\scripts\run-tests.bat unit`
- **Integration Tests**: `.\scripts\run-tests.bat integration`
- **Architecture Audit**: `.\scripts\run-tests.bat architecture`
- **All Tests**: `.\scripts\run-tests.bat all`

Note: Set `TEST_MODE=true` environment variable when running tests manually.

## 📁 Project Structure

- `apps/backend/`: Core FastAPI application source code.
- `frontend/next-app/`: Next.js frontend application.
- `docs/`: Comprehensive technical documentation (Architecture, API Reference, Deployment, etc.).
- `scripts/`: Utility scripts for database initialization, chaos engineering, performance testing, and architectural linting.
- `migrations/`: Alembic database migrations.
- `monitoring/`: Reliability and observability modules.
- `k8s/`: Kubernetes deployment manifests.

## 🛠️ Development Conventions

- **Async First**: Use `httpx.AsyncClient` for all external HTTP calls; avoid blocking the event loop.
- **Strict Typing**: Leverage Pydantic V2 for data validation and SQLAlchemy 2.0 for database interactions.
- **Structured Concurrency**: Use `anyio.TaskGroup` for managing concurrent background tasks.
- **Service Patterns**: Singletons should be managed via the `ServiceContainer` found in `backend.api.dependencies`.
- **Cultural Awareness**: Campaigns should support 6 Indian languages (Hindi, English, Tamil, etc.) with cultural validation scoring.
- **Architectural Guardrails**: Use `scripts/arch-lint.py` to ensure compliance with design patterns (no global state, tracked background tasks).

## 📚 Key Documentation

- [README.md](README.md): High-level overview and features.
- [ARCHITECTURE.md](ARCHITECTURE.md): Deep dive into system design and data flows.
- [API_REFERENCE.md](docs/API_REFERENCE.md): Detailed endpoint documentation.
- [CONTRIBUTING.md](docs/CONTRIBUTING.md): Guidelines for development and PRs.
- [PERFORMANCE_OPTIMIZATION.md](docs/PERFORMANCE_OPTIMIZATION.md): Best practices for low-latency operations.
