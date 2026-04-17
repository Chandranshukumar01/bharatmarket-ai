# UNIT TEST INTELLIGENCE SYSTEM — MASTER INDEX
**Schema Version:** 2.0  
**Last Updated:** 2025-01-27  
**Status:** INFRASTRUCTURE COMPLETE — ANALYSIS PENDING  

---

## SYSTEM STATS

| Metric | Value |
|---|---|
| Total Test Modules | 166 |
| Total Intelligence Folders | 166 |
| JSON Files Created | 996 |
| JSON Files per Module | 6 |
| Top-Level Module Clusters | 17 |

---

## ROOT FILES

| File | Purpose |
|---|---|
| `00_GLOBAL_RULES.md` | Absolute non-negotiable rules for AI agent |
| `01_SCHEMA_DEFINITION.md` | JSON schema specs for all 6 file types |
| `02_EXECUTION_PROTOCOL.md` | 10-phase execution contract |
| `MASTER_PROMPT.md` | Copy-paste prompt for AI agent per test file |
| `INDEX.md` | This file |

---

## MODULE REGISTRY

### 📁 api/ — 30 test clusters | 170 JSON files

#### api/middleware/
- `api/middleware/test_auth_middleware`
- `api/middleware/test_middleware_backfill`
- `api/middleware/test_security`
- `api/middleware/test_security_extended`

#### api/routes/
- `api/routes/test_analytics`
- `api/routes/test_api_privacy`
- `api/routes/test_campaign_stream_manager`
- `api/routes/test_campaigns_generate`
- `api/routes/test_forecasting`
- `api/routes/test_optimization`
- `api/routes/test_predictions`
- `api/routes/test_security_isolation`
- `api/routes/test_segments`
- `api/routes/test_webhooks`

#### api/ (flat)
- `api/test_analytics_routes`
- `api/test_campaign_stream_unit`
- `api/test_competitive`
- `api/test_dependencies`
- `api/test_lifespan`
- `api/test_main`
- `api/test_main_exec`
- `api/test_metrics_auth`
- `api/test_middleware`
- `api/test_middleware_cache_control`
- `api/test_privacy_routes` ← SAMPLE POPULATED
- `api/test_prompt_analytics`
- `api/test_search_routes`
- `api/test_versioning`

---

### 📁 campaign/ — 1 test cluster | 6 JSON files
- `campaign/test_optimizer`

---

### 📁 core/ — 11 test clusters | 54 JSON files

#### core/cache/
- `core/cache/test_manager`
- `core/cache/test_prediction`

#### core/common/
- `core/common/test_batch_processor_critical`

#### core/ (flat)
- `core/test_common_utils`
- `core/test_config_loader`
- `core/test_settings`
- `core/test_timeout`
- `core/test_validation`
- `core/test_versioning`

---

### 📁 domain/ — 69 test clusters | 372 JSON files

#### domain/ai/
- `domain/ai/test_ai_governance_unit`
- `domain/ai/test_llm`
- `domain/ai/test_llm_critical`

#### domain/auth/
- `domain/auth/test_auth_security`

#### domain/campaign/
- `domain/campaign/test_ab_testing`
- `domain/campaign/test_analyzer`
- `domain/campaign/test_budget`
- `domain/campaign/test_finalizer`
- `domain/campaign/test_generator`
- `domain/campaign/test_logic`
- `domain/campaign/test_segmentation`

#### domain/common/
- `domain/common/test_background_tasks`
- `domain/common/test_background_tasks_unit`

#### domain/prediction/
- `domain/prediction/test_orchestrator`
- `domain/prediction/test_service`

#### domain/privacy/
- `domain/privacy/test_consent`
- `domain/privacy/test_data_protection`
- `domain/privacy/test_idempotency`

#### domain/quality/
- `domain/quality/test_evaluation`

#### domain/ (flat — 41 files)
- `domain/test_attribution`
- `domain/test_auto_optimizer_unit`
- `domain/test_background_tasks_extended`
- `domain/test_background_tasks_unit`
- `domain/test_budget_manager`
- `domain/test_campaign_generation`
- `domain/test_campaign_optimizer_real`
- `domain/test_chroma_store_async`
- `domain/test_circuit_breaker`
- `domain/test_competitive_analytics`
- `domain/test_competitive_intelligence_extended`
- `domain/test_data_principal_rights_unit`
- `domain/test_domain_ab_testing`
- `domain/test_domain_background_tasks`
- `domain/test_domain_sqlite_pool`
- `domain/test_domain_workflows`
- `domain/test_drift_monitor`
- `domain/test_embeddings`
- `domain/test_graph_attribution`
- `domain/test_hallucination`
- `domain/test_idempotency_extended`
- `domain/test_indian_validators`
- `domain/test_input_validation_critical`
- `domain/test_lineage_tracker_unit`
- `domain/test_ltv_service`
- `domain/test_market_calibration`
- `domain/test_memory_store`
- `domain/test_orchestrator`
- `domain/test_order`
- `domain/test_performance_monitor`
- `domain/test_persistence`
- `domain/test_prediction_service_comprehensive`
- `domain/test_prediction_service_edge_cases`
- `domain/test_pricing_engine`
- `domain/test_privacy_idempotency`
- `domain/test_prompt_optimizer_logic`
- `domain/test_segmentation`
- `domain/test_semantic_cache`
- `domain/test_service`
- `domain/test_store`
- `domain/test_store_critical`
- `domain/test_validators`
- `domain/test_vector_store_critical`

---

### 📁 infrastructure/ — 6 test clusters | 36 JSON files
- `infrastructure/test_cache_manager`
- `infrastructure/test_chroma`
- `infrastructure/test_embeddings`
- `infrastructure/test_infra_circuit_breaker`
- `infrastructure/test_redis_client`
- `infrastructure/test_redis_instrumented`

---

### 📁 middleware/ — 1 test cluster | 6 JSON files
- `middleware/test_core`

---

### 📁 models/ — 4 test clusters | 12 JSON files
- `models/campaign/nodes/test_generator_critical`
- `models/test_schemas`

---

### 📁 observability/ — 4 test clusters | 24 JSON files
- `observability/test_anomaly`
- `observability/test_drift`
- `observability/test_slo`
- `observability/test_system_metrics`

---

### 📁 quality_control/ — 6 test clusters | 30 JSON files
- `quality_control/policies/test_init`
- `quality_control/test_control_plane`
- `quality_control/test_deployment_critical`
- `quality_control/test_integration`
- `quality_control/test_quality_metrics`

---

### 📁 security/ — 1 test cluster | 6 JSON files
- `security/test_core`

---

### 📁 services/ — 24 test clusters | 138 JSON files
- `services/test_batch_processor_unit`
- `services/test_breach_notification_unit`
- `services/test_email_service`
- `services/test_forecast_accuracy_tracker_unit`
- `services/test_gemini_service_unit`
- `services/test_hallucination_detector_unit`
- `services/test_llm_cost_tracker_unit`
- `services/test_llm_guardrails_critical`
- `services/test_order_service`
- `services/test_prompt_optimizer_service`
- `services/test_search_service`
- `services/test_secrets_manager_unit`
- `services/test_segmentation_service`
- `services/test_service_ab_testing`
- `services/test_service_drift_monitor`
- `services/test_service_performance_monitor`
- `services/test_service_prompt_optimizer`
- `services/test_service_sqlite_pool`
- `services/test_slo_definitions_unit`
- `services/test_timegpt_service`
- `services/test_vector_store`
- `services/test_whatsapp_service`
- `services/vector_store/test_factory`

---

### 📁 stress/ — 2 test clusters | 12 JSON files
- `stress/test_adversarial_stress`
- `stress/test_concurrency_stress`

---

### 📁 system_layer/ — 12 test clusters | 66 JSON files
- `system_layer/campaign/test_generator`
- `system_layer/test_api_boundary`
- `system_layer/test_app_metrics`
- `system_layer/test_backend_persistence`
- `system_layer/test_cache_tiers`
- `system_layer/test_campaign_generate_coverage`
- `system_layer/test_competitive_intelligence`
- `system_layer/test_health`
- `system_layer/test_persistence_comprehensive`
- `system_layer/test_prediction_service`
- `system_layer/test_self_healing_extra`

---

### 📁 utils/ — 8 test clusters | 48 JSON files
- `utils/test_async_singleflight`
- `utils/test_event_loop_monitor`
- `utils/test_supervisor`
- `utils/test_supervisor_critical`
- `utils/test_task_manager`
- `utils/test_thread_pool_monitor`
- `utils/test_utils`
- `utils/test_utils_governance`

---

### 📁 validation/ — 1 test cluster | 6 JSON files
- `validation/test_drift_detection`

---

### 📁 root level — 2 test clusters | 12 JSON files
- `test_adapter`
- `test_attribution`

---

## PER-MODULE FILE SCHEMA

Every folder under `modules/` contains exactly these 6 files:

| File | Purpose | Status |
|---|---|---|
| `FUNCTION_MAP.json` | function → test_ids + counts | PENDING_ANALYSIS |
| `INPUT_SPACE.json` | input_vector → test mapping (exact values) | PENDING_ANALYSIS |
| `TEST_MATRIX.json` | atomic test record (one entry per test) | PENDING_ANALYSIS |
| `COVERAGE_MAP.json` | line/branch coverage per test | PENDING_ANALYSIS |
| `ASSERTION_MAP.json` | assertion patterns + subset detection | PENDING_ANALYSIS |
| `DUPLICATE_INDEX.json` | clusters, conflicts, value scores | PENDING_ANALYSIS |

---

## HOW TO RUN ANALYSIS (AI AGENT WORKFLOW)

**Step 1:** Open `MASTER_PROMPT.md` — copy the full prompt  
**Step 2:** Feed it + ONE test file at a time to your AI agent  
**Step 3:** Agent outputs 6 JSON blobs  
**Step 4:** Paste each blob into the corresponding file in `modules/<path>/`  
**Step 5:** Change `"status": "PENDING_ANALYSIS"` → `"status": "COMPLETE"`  
**Step 6:** Cross-file duplicate detection: compare DUPLICATE_INDEX.json across files in same module  

**NEVER:**
- Feed multiple test files in one run
- Accept outputs with assumed/inferred values
- Accept % coverage (must be line/branch level)

---

## ANALYSIS PRIORITY ORDER (HIGHEST ROI FIRST)

1. `domain/test_prediction_service_comprehensive` — high complexity
2. `domain/test_competitive_intelligence_extended` — likely duplicates
3. `api/routes/test_campaigns_generate` — core business logic
4. `domain/campaign/*` — 7 files, cross-file duplicates likely
5. `services/*` — 24 files, high service overlap risk
6. `domain/privacy/*` — 3 files, compliance-critical
7. Everything else in alphabetical order
