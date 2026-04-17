# Service Migration Research & Categorization

I have audited the 76 files in `apps/backend/services/`. Based on the architectural standards defined in `ARCHITECTURE.md`, I've categorized them into their target destinations.

## 1. Core Layer (`apps/backend/core/`)
Cross-cutting concerns, utilities, and base configurations.

| File | Target Subdirectory | Rationale |
|------|---------------------|-----------|
| `constants.py` | `core/common/` | Global constants used across layers |
| `config_loader.py` | `core/config/` | Environment and app configuration loading |
| `observability.py` | `core/observability/` | Logging, metrics, and tracing bootstrapping |
| `idempotency.py` | `core/common/` | Request idempotency utilities |
| `lazy_loader.py` | `core/common/` | Dynamic import/lazy initialization logic |
| `lazy_loaders.py` | `core/common/` | (Merge with lazy_loader.py if redundant) |
| `clients.py` | `core/common/` | Base client abstractions |
| `secrets_manager.py` | `core/security/` | Secret retrieval logic |
| `slo_definitions.py` | `core/observability/` | SLO and SLI thresholds |
| `glitchtip_config.py` | `core/observability/` | GlitchTip/Sentry integration |
| `input_validation.py` | `core/common/` | Reusable pydantic/data validation logic |

## 2. Infrastructure Layer (`apps/backend/infrastructure/`)
Adapters for external systems, database clients, and hardware-specific optimizations.

| File | Target Subdirectory | Rationale |
|------|---------------------|-----------|
| `db.py` | `infrastructure/` | SQLAlchemy engine and session creation |
| `db_routing.py` | `infrastructure/` | Read/Write replica routing logic |
| `sqlite_pool.py` | `infrastructure/` | Async SQLite connection pooling |
| `redis_manager.py` | `infrastructure/` | Redis client and management |
| `cache_manager.py` | `infrastructure/` | (Depends on logic: likely infrastructure if focused on persistence) |
| `checkpointer.py` | `infrastructure/` | LangGraph postgres/memory checkpointer |
| `sqlite_checkpointer.py` | `infrastructure/` | (If exists) SQLite checkpointer adapter |
| `search_service.py` | `infrastructure/` | ChromaDB/Vector store adapter |
| `rag_chroma.py` | `infrastructure/` | Low-level ChromaDB interaction |
| `email_service.py` | `infrastructure/` | Resend/SMTP adapter |
| `whatsapp_service.py` | `infrastructure/` | WhatsApp Business API adapter |
| `webhook_service.py` | `infrastructure/` | Outbound webhook delivery |
| `pdf_service.py` | `infrastructure/` | Headless Chrome / PDF generation infrastructure |
| `batch_processor.py` | `infrastructure/` | Low-level Celery/TaskQueue worker management |

## 3. Domain Layer (`apps/backend/domain/`)
Business logic grouped by bounded contexts.

### 3.1 Campaigns (`domain/campaign/`)
| File | Target | Rationale |
|------|--------|-----------|
| `ab_testing.py` | `domain/campaign/ab_testing/` | Experiment management |
| `budget_manager.py` | `domain/campaign/optimization/` | Budget allocation logic |
| `campaign_conversion_tracker.py`| `domain/campaign/analytics/` | Conversion event processing |
| `campaign_critic.py` | `domain/campaign/ai/` | LLM-based campaign review |
| `auto_optimizer.py` | `domain/campaign/optimization/` | Reinforcement learning / tuning |
| `quality_judge.py` | `domain/campaign/ai/` | Content quality scoring |

### 3.2 Analytics & Attribution (`domain/analytics/`)
| File | Target | Rationale |
|------|--------|-----------|
| `analytics_store.py` | `domain/analytics/` | Business metrics aggregation |
| `attribution_service.py` | `domain/analytics/attribution/` | Multi-touch attribution logic |
| `graph_attribution.py` | `domain/analytics/attribution/` | Neo4j-based path analysis |
| `lineage_tracker.py` | `domain/analytics/linage/` | Data provenance tracking |

### 3.3 Predictions & Forecasting (`domain/prediction/`)
| File | Target | Rationale |
|------|--------|-----------|
| `prediction_orchestrator.py` | `domain/prediction/` | Multi-model coordination |
| `prediction_service.py` | `domain/prediction/` | Prediction lifecycle |
| `timegpt_service.py` | `domain/prediction/timegpt/` | Azure TimeGPT integration logic |
| `forecast_accuracy_tracker.py`| `domain/prediction/monitoring/` | Model drift/accuracy checks |
| `drift_monitor.py` | `domain/prediction/monitoring/` | Data/Concept drift detection |

### 3.4 Trust, Privacy & Governance (`domain/privacy/`)
| File | Target | Rationale |
|------|--------|-----------|
| `adversarial_shield.py` | `domain/privacy/adversarial/` | Prompt injection defense |
| `semantic_firewall.py` | `domain/privacy/firewall/` | Intent validation |
| `hallucination_detector.py` | `domain/privacy/hallucination/` | AI output verification |
| `consent_manager.py` | `domain/privacy/consent/` | DPDP compliance logic |
| `data_protection.py` | `domain/privacy/security/` | PII masking / encryption logic |
| `ai_governance.py` | `domain/privacy/governance/` | Model usage/cost/policy compliance |
| `data_principal_rights.py` | `domain/privacy/governance/` | Citizen data rights management |
| `breach_notification.py` | `domain/privacy/governance/` | Incident response logic |

### 3.5 Intelligence & Knowledge (`domain/ai/`)
| File | Target | Rationale |
|------|--------|-----------|
| `gemini_service.py` | `domain/ai/llm/` | Google Gemini model logic |
| `prompt_optimizer.py` | `domain/ai/llm/` | Dynamic prompt construction |
| `graphrag.py` | `domain/ai/knowledge/` | Knowledge graph RAG logic |
| `graphrag_vector.py` | `domain/ai/knowledge/` | Vector-assisted GraphRAG |
| `indian_market_calibration.py`| `domain/ai/market/` | Cultural/Regional context logic |
| `intelligence_engine.py` | `domain/ai/knowledge/` | Semantic reasoning engine |

## 4. Unmapped / Redundant Files
| File | Status | Note |
|------|--------|------|
| `db_models.py` | Move to Models | Should be in `apps/backend/models/` |
| `persistence.py` | Core/Models | Legacy persistence wrapper, audit for usage |
| `validation.py` | Domain/Core | Likely overlaps with `input_validation.py` |
| `auth_security.py` | Core/Security | Likely overlaps with middleware |

## Next Steps
1.  **Dry Run**: Verify internal imports using `grep` to ensure moving one file doesn't break 50 others.
2.  **Incremental Migration**: Move files in small batches (e.g., Core first, then Infrastructure, then Domain).
3.  **Forwarding Links**: Create `services/filename.py` as a proxy that imports from the new location to avoid breaking external callers during migration.
