# SYSTEM_OVERVIEW.md

## Project Name: BharatMarket AI

## 1. Core Modules
- **API Layer**: FastAPI application routing HTTP requests, handling middleware (Auth, Rate Limiting, Audit). Located in `backend/api/`.
- **Business Logic Layer**: Domain specific services handling generation, optimization, and intelligence. Located in `backend/services/`.
- **Data Layer**: PostgreSQL database operations and SQLAlchemy ORM models. Located in `backend/db/` and `backend/models/`.
- **Agent Layer (Antigravity)**: Internal ML integrations, prediction cache operations, and external API integrations (TimeGPT, LLM). Located in `backend/services/` (e.g. `gemini_service.py`, `timegpt_service.py`).
- **Pipelines**: Background tasks and batch processors orchestrating long-running LLM and data tasks. Located in `backend/services/background_tasks.py` and `backend/services/batch_processor.py`.
- **External Services**: Vector store (ChromaDB), Authentication (Clerk), Email (Resend/SendGrid), WhatsApp Business API.

## 2. Flow (VERY IMPORTANT)
User Request (Next.js) → FastAPI Gateway (Middleware execution) → Route Handler → Business Service (Validation, Cache Check, Logic) → Agent/External API/DB (PostgreSQL/Redis/Neo4j) → Response formatted to User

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
