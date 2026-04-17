# 00 — SYSTEM RULES (ABSOLUTE CONSTRAINTS)

> **Version**: 1.0.0  
> **Last Updated**: 2026-04-16  
> **Status**: 🔒 LOCKED — Do NOT modify without explicit human approval  

---

## 🚫 RULE 0: Memory Bank Protocol

Before **every** task you MUST:
1. **READ** all files in `/memory/` from `00_` to `04_`.
2. **PLAN** — output 3 bullet points of exactly what files you will touch.
3. **EXECUTE** — write code, run tests, verify against `01_ARCHITECTURE.md`.
4. **UPDATE** — check off completed items in `04_ACTIVE_PHASE.md`. If a phase is done, update `03_MASTER_CHECKLIST.md` and generate the next phase.

---

## 1. Tech Stack Lock — DO NOT DEVIATE

### Backend (Python 3.12)
| Component | Locked Version | Notes |
|-----------|---------------|-------|
| Python | 3.12.10 | Use `py -3.12` on Windows |
| FastAPI | >=0.135.1 | ASGI, async-first |
| Pydantic | v2.12+ | Data validation, `BaseSettings` |
| SQLAlchemy | 2.0.48+ | Async ORM via `asyncpg` |
| LangGraph | >=1.0.10 | Agentic AI workflows |
| LangChain | >=1.2.10 | LLM orchestration |
| Redis | >=7.2.1 | L2 cache, rate limiting, sessions |
| AnyIO | >=4.12.1 | Structured concurrency |
| Uvicorn | >=0.41.0 | ASGI server (uvloop + httptools) |
| ORJSON | >=3.11.7 | Fast JSON serialization |
| Structlog | >=25.5.0 | Structured logging |
| Pydantic-Settings | >=2.13.1 | Environment config loader |

### Frontend (Next.js 16)
| Component | Locked Version | Notes |
|-----------|---------------|-------|
| Next.js | 16.1.6 | App Router, React 19 |
| React | 19.2.3 | Server Components |
| TypeScript | ^5 | Strict mode |
| Tailwind CSS | ^4 | Utility-first styling |
| Clerk | ^6.37.1 | Authentication |
| Shadcn UI | via Radix primitives | Component library |
| Zustand | ^5.0.11 | Client state management |
| Recharts | ^3.7.0 | Data visualization |
| Zod | ^4.3.6 | Schema validation |

### Data Stores
| Store | Version | Purpose |
|-------|---------|---------|
| PostgreSQL | 15 | Primary ACID relational store |
| Redis | 7-alpine | L2 cache, sessions, rate limiting |
| Neo4j | 5.15 | Graph DB for campaign attribution |
| ChromaDB | >=0.5.23 | Vector DB for semantic search |
| SQLite | (embedded) | L3 persistent prediction cache |

### Infrastructure
| Component | Purpose |
|-----------|---------|
| Docker Compose | Local development orchestration |
| Prometheus | Metrics collection |
| Grafana | Monitoring dashboards |
| Alembic | Database migrations |

---

## 2. Coding Conventions — STRICTLY ENFORCED

### Python Backend Rules

```
RULE-PY-01: Async-first. Use `httpx.AsyncClient` for ALL external HTTP calls.
RULE-PY-02: Never use bare `asyncio.create_task()`. Use TaskManager or AnyIO TaskGroup.
RULE-PY-03: No `@lru_cache` on stateful services. Use ServiceContainer.
RULE-PY-04: No module-level global mutable state (`_instance = None`, `_state = {}`).
RULE-PY-05: Use Pydantic v2 models for ALL request/response validation.
RULE-PY-06: Use `structlog` for ALL logging. Never `print()` or bare `logging`.
RULE-PY-07: Use `anyio.move_on_after()` or `anyio.fail_after()` for timeouts.
RULE-PY-08: All imports from backend use `from backend.xxx` (relative to apps/).
RULE-PY-09: Never use `from apps.backend.xxx` — this causes circular imports.
RULE-PY-10: Environment config ONLY via `get_settings()` from `backend.core.config.settings`.
RULE-PY-11: Singletons MUST be managed through `ServiceContainer` in `backend.di.container`.
RULE-PY-12: Use `anyio.to_thread.run_sync()` to offload blocking operations.
```

### Frontend Rules

```
RULE-FE-01: Use App Router (not Pages Router).
RULE-FE-02: Use Server Components by default; `"use client"` only when needed.
RULE-FE-03: Use Tailwind CSS v4 for styling.  
RULE-FE-04: Use Clerk for all authentication flows.
RULE-FE-05: Use Zustand for client-side state management.
RULE-FE-06: Use Zod for form validation schemas.
RULE-FE-07: All API calls go through `src/lib/` utility functions.
```

### Test Rules

```
RULE-TEST-01: Framework is `pytest` (>=9.0.2) with `pytest-asyncio` (>=1.3.0).
RULE-TEST-02: asyncio_mode = auto. All async tests auto-detected.
RULE-TEST-03: Set `TEST_MODE=true` before ANY test execution.
RULE-TEST-04: PYTHONPATH includes `apps/` directory (configured in pytest.ini).
RULE-TEST-05: Test paths: `tests/` (main) and `backend/tests/` (inner backend tests).
RULE-TEST-06: Use markers: unit, integration, slow, architecture, golden, chaos.
RULE-TEST-07: Mock external services (LLM, Redis, Neo4j) in unit tests.
RULE-TEST-08: Use `tests/fixtures/` modules for shared fixtures.
RULE-TEST-09: Timeout per test: 30 seconds maximum.
RULE-TEST-10: Coverage target: >=80% on critical paths.
```

---

## 3. Forbidden Patterns — ABSOLUTE BAN

| Pattern | Why Banned | Alternative |
|---------|-----------|-------------|
| `asyncio.create_task()` without tracking | Fire-and-forget leaks | `TaskManager` or `anyio.TaskGroup` |
| `@lru_cache` on services | State leaks across tests | `ServiceContainer.register()` |
| `from apps.backend.xxx` | Circular imports | `from backend.xxx` |
| Module-level singletons | Test isolation breaks | `ServiceContainer` |
| `time.sleep()` in async code | Blocks event loop | `await asyncio.sleep()` |
| `requests.get/post` | Blocks event loop | `httpx.AsyncClient` |
| `print()` for logging | No structure | `structlog.get_logger()` |
| Wildcard CORS in production | Security vulnerability | Explicit origin list |
| Hardcoded secrets | Security violation | `.env` + `SecretStr` |
| `git push --force` | History destruction | `git push` (normal) |

---

## 4. File Naming Conventions

```
Backend source:     snake_case.py          (e.g., campaign_service.py)
Backend tests:      test_<module>.py       (e.g., test_campaign_service.py)
Frontend components: kebab-case.tsx        (e.g., campaign-card.tsx)
Frontend pages:     page.tsx / layout.tsx   (Next.js App Router convention)
Config files:       snake_case.yaml/.json  (e.g., cities.yaml)  
Migration files:    Alembic auto-generated (e.g., 001_initial.py)
```

---

## 5. Dependency Management

```
RULE-DEP-01: NEVER add a new pip package without explicit human approval.
RULE-DEP-02: NEVER add a new npm package without explicit human approval.
RULE-DEP-03: Pin minimum versions with >= (e.g., fastapi>=0.135.1).
RULE-DEP-04: Run `pip-audit` before any deployment.
RULE-DEP-05: Backend deps in requirements.txt. Test deps in requirements-test.txt.
RULE-DEP-06: Frontend deps managed via package.json in frontend/next-app/.
```

---

## 6. Security Rules

```
RULE-SEC-01: All API keys via environment variables, never committed to git.
RULE-SEC-02: Clerk handles all authentication (backend + frontend).
RULE-SEC-03: CORS explicitly configured per environment.
RULE-SEC-04: Rate limiting enforced via Redis-backed middleware.
RULE-SEC-05: Debug endpoints gated behind `is_production` check.
RULE-SEC-06: Metrics endpoint requires Bearer token authentication.
RULE-SEC-07: Health endpoints bypass middleware stack (mounted before middleware).
RULE-SEC-08: Input validation via Pydantic models on all endpoints.
```

---

## 7. Git / Version Control

```
RULE-GIT-01: Never commit .env, .coverage, __pycache__, node_modules.
RULE-GIT-02: Commit messages: conventional commits (feat:, fix:, refactor:, test:, docs:).
RULE-GIT-03: Run tests before pushing.
RULE-GIT-04: The memory/ directory is part of the repo and MUST stay updated.
```

---

*This file is the supreme law of this project. Every action, every line of code, must comply.*
