# 01 - COMPLETE FILE INVENTORY

**Purpose**: Every single file in the project with location and purpose  
**Snapshot Date**: April 3, 2026 (Post-cleanup, Pre-reorganization)

---

## ROOT LEVEL FILES (27 items)

| File | Purpose | Size | Critical? |
|------|---------|------|-----------|
| `.coveragerc` | Coverage config | 206 B | No |
| `.env` | Local env vars | 729 B | YES - secrets |
| `.env.example` | Env template | 1260 B | No |
| `.env.production.example` | Prod env template | 2330 B | No |
| `.gitignore` | Git ignore rules | 4249 B | No |
| `.pre-commit-config.yaml` | Pre-commit hooks | 994 B | No |
| `.python-version` | Python version | 9 B | No |
| `.secrets.baseline` | Secret scanning config | 5728 B | No |
| `ARCHITECTURE.md` | System architecture doc | 18485 B | Yes - reference |
| `DEPLOYMENT.md` | Deployment guide | 7453 B | Yes - ops |
| `Dockerfile` | Docker build | 2662 B | Yes - build |
| `Dockerfile.slim` | Slim Docker build | 1780 B | Yes - build |
| `LICENSE` | License file | 1095 B | No |
| `README.md` | Main documentation | 11480 B | Yes - onboarding |
| `alembic.ini` | DB migrations config | 5011 B | Yes - DB |
| `docker-compose.integration.yml` | Integration compose | 4560 B | Yes - testing |
| `docker-compose.override.yml` | Override compose | 1822 B | Yes - local dev |
| `docker-compose.test.yml` | Test compose | 2896 B | Yes - testing |
| `docker-compose.yml` | Main compose | 4361 B | YES - critical |
| `netlify.toml` | Netlify config | 541 B | No |
| `pgbouncer.ini` | PgBouncer config | 3015 B | Yes - prod |
| `pytest.ini` | Pytest config | 2654 B | Yes - testing |
| `render.yaml` | Render deploy config | 1521 B | No |
| `requirements.txt` | Python deps | 4267 B | YES - critical |
| `supabase_policies.sql` | DB policies | 821 B | Yes - security |
| `vercel.json` | Vercel config | 563 B | No |

---

## BACKEND STRUCTURE (207 items)

### backend/api/ (47 items)
**CRITICAL**: Entry point and HTTP layer

| File | Purpose | Size |
|------|---------|------|
| `__init__.py` | Module init | 20 B |
| `admin.py` | Admin routes | 3209 B |
| `body_buffer_middleware.py` | Middleware | 2096 B |
| `clerk_auth.py` | Auth logic | 7734 B |
| `competitive.py` | Competitive routes | 11878 B |
| `demo.py` | Demo endpoints | 4148 B |
| `dependencies.py` | DI container | 10837 B | **CRITICAL** |
| `lifespan.py` | App lifespan | 1499 B | **CRITICAL** |
| `main.py` | App entry | 33529 B | **CRITICAL** |
| `middleware/` | Middleware folder | 1 item |
| `middleware.py` | Main middleware | 12728 B | **CRITICAL** |
| `prompt_analytics.py` | Analytics routes | 5939 B |
| `routes/` | API routes | 33 items | **CRITICAL** |
| `security_middleware.py` | Security | 9372 B |
| `versioning.py` | API versioning | 3130 B |

### backend/api/routes/ (33 items)
| File | Purpose | Domain |
|------|---------|--------|
| `__init__.py` | Route exports | - |
| `analytics.py` | Analytics endpoints | Analytics |
| `attribution.py` | Attribution endpoints | Attribution |
| `budget.py` | Budget endpoints | Campaign |
| `cache_examples.py` | Cache examples | Examples |
| `campaign_stream.py` | Campaign streaming | Campaign |
| `campaign_stream_manager.py` | Stream manager | Campaign |
| `campaigns/` | Campaign routes | Campaign |
| `developer/` | Dev routes | Dev |
| `emails.py` | Email endpoints | Communication |
| `evaluation.py` | Evaluation endpoints | AI |
| `forecasting.py` | Forecasting endpoints | Prediction |
| `history.py` | History endpoints | Analytics |
| `optimization.py` | Optimization endpoints | Campaign |
| `pdf.py` | PDF endpoints | Utils |
| `predictions.py` | Prediction endpoints | Prediction |
| `privacy.py` | Privacy endpoints | Privacy |
| `routing_examples.py` | Route examples | Examples |
| `search.py` | Search endpoints | Analytics |
| `segments.py` | Segment endpoints | Analytics |
| `validators.py` | Validators | Utils |
| `webhooks.py` | Webhook endpoints | Communication |

### backend/services/ (86 items) - MESSY DUMPING GROUND
**WILL BE REORGANIZED INTO DOMAINS**

| File | Purpose | Target Domain | Dependencies |
|------|---------|---------------|--------------|
| `__init__.py` | Service exports | - | - |
| `ab_testing.py` | A/B testing | campaign | db, models |
| `adversarial_shield.py` | Security | ai | - |
| `ai_cache.py` | AI caching | ai | redis |
| `ai_governance.py` | AI governance | ai | - |
| `analytics_store.py` | Analytics storage | analytics | db, cache |
| `attribution_service.py` | Attribution | attribution | db |
| `auth_security.py` | Auth/security | core | - |
| `auto_optimizer.py` | Auto optimization | campaign | db |
| `background_tasks.py` | Background jobs | common | - |
| `batch_processor.py` | Batch processing | common | - |
| `breach_notification.py` | Breach alerts | privacy | email |
| `budget_manager.py` | Budget mgmt | campaign | db |
| `cache_manager.py` | Cache mgmt | core | redis |
| `campaign_conversion_tracker.py` | Conversion tracking | campaign | db |
| `campaign_critic.py` | Campaign review | campaign | ai |
| `chaos_controller.py` | Chaos testing | core | - |
| `checkpointer.py` | State checkpoint | ai | db |
| `clients.py` | External clients | core | - |
| `competitive_intelligence.py` | Competitor analysis | analytics | - |
| `config_loader.py` | Config loading | core | - |
| `consent_manager.py` | Consent mgmt | privacy | db |
| `constants.py` | Constants | core | - |
| `context_sanitizer.py` | Data sanitization | ai | - |
| `data_principal_rights.py` | DPDP rights | privacy | db |
| `data_protection.py` | Data protection | privacy | - |
| `data_quality.py` | Data quality | analytics | - |
| `db.py` | **DUPLICATE** - will merge | core | - |
| `db_models.py` | **DUPLICATE** - will merge | core | - |
| `db_routing.py` | DB routing | core | - |
| `drift_monitor.py` | Model drift | ai | - |
| `email_service.py` | Email | communication | - |
| `evaluation.py` | Model eval | ai | - |
| `forecast_accuracy_tracker.py` | Forecast tracking | prediction | db |
| `gemini_service.py` | Gemini AI | ai | - |
| `glitchtip_config.py` | Error tracking | core | - |
| `graph_attribution.py` | Graph analytics | attribution | neo4j |
| `graphrag.py` | Graph RAG | ai | neo4j |
| `graphrag_vector.py` | Vector RAG | ai | chroma |
| `hallucination_detector.py` | Hallucination detect | ai | - |
| `idempotency.py` | Idempotency | core | db |
| `indian_market_calibration.py` | Market calibration | prediction | - |
| `input_validation.py` | Validation | core | - |
| `intelligence_engine.py` | Intelligence | analytics | ai |
| `lazy_loaders.py` | Lazy loading | core | - |
| `lineage_tracker.py` | Data lineage | core | db |
| `llm_cost_tracker.py` | Cost tracking | ai | - |
| `llm_guardrails.py` | LLM safety | ai | - |
| `observability.py` | Observability | core | - |
| `optimization/` | Optimization services | campaign | 6 items |
| `order_service.py` | Orders | campaign | db |
| `pdf_service.py` | PDF generation | utils | - |
| `performance_monitor.py` | Performance | core | - |
| `persistence.py` | Data persistence | core | db |
| `prediction_cache.py` | **DUPLICATE** - will merge | prediction | - |
| `prediction_orchestrator.py` | Prediction flow | prediction | db, ai |
| `prediction_service.py` | Predictions | prediction | - |
| `prompt_optimizer.py` | Prompt optimization | ai | - |
| `quality_judge.py` | Quality check | ai | - |
| `rag_chroma.py` | Chroma RAG | ai | chroma |
| `red_team_agent.py` | Security testing | ai | - |
| `sdk_generator_templates.py` | SDK templates | dev | - |
| `search_service.py` | Search | analytics | db |
| `secrets_manager.py` | Secrets | core | - |
| `segmentation_service.py` | Segmentation | analytics | db |
| `self_healing.py` | Auto recovery | common | - |
| `semantic_firewall.py` | Content filter | ai | - |
| `shadow_manager.py` | Shadow testing | core | - |
| `slo_definitions.py` | SLO configs | core | - |
| `sqlite_pool.py` | SQLite pool | core | - |
| `timegpt_service.py` | TimeGPT | prediction | - |
| `validation.py` | Validation | core | - |
| `vector_store/` | Vector storage | ai | 7 items |
| `webhook_service.py` | Webhooks | communication | - |
| `whatsapp_service.py` | WhatsApp | communication | - |

### backend/models/ (14 items)
| File | Purpose |
|------|---------|
| `__init__.py` | Module init |
| `campaign/` | Campaign models | 9 items |
| `config_schemas.py` | Config schemas |
| `langgraph_workflow.py` | Workflow models |
| `schemas.py` | Base schemas |
| `segmentation.py` | Segmentation models |

### backend/db/ (7 items)
**WILL MERGE WITH services/db.py**
| File | Purpose |
|------|---------|
| `__init__.py` | DB module |
| `base.py` | Base models |
| `connection.py` | Connection mgmt |
| `models.py` | DB models |
| `queries.py` | Raw queries |
| `session.py` | Session mgmt |
| `vector_store.py` | Vector operations |

### Other Backend Folders
| Folder | Items | Purpose |
|--------|-------|---------|
| `config/` | 2 | Config utilities |
| `core/` | 1 | Core utilities |
| `decorators/` | 1 | Decorators |
| `di/` | 3 | Dependency injection |
| `domain/` | 2 | Domain logic |
| `infrastructure/` | 6 | Infrastructure |
| `middleware/` | 4 | Middleware |
| `observability/` | 6 | Monitoring |
| `security/` | 2 | Security |
| `tests/` | 16 | Backend tests |
| `utils/` | 8 | Utilities |

---

## CONFIG/ (7 items)
| File | Purpose |
|------|---------|
| `__init__.py` | Module init |
| `cities.yaml` | City data |
| `festivals.yaml` | Festival data |
| `logging_config.py` | Logging config |
| `postgres/` | Postgres config | 1 item |
| `prometheus.yml` | Metrics config |
| `settings.py` | **MAIN SETTINGS** | 16865 B | **CRITICAL** |

---

## TESTS/ (84 items)

| Folder | Items | Purpose |
|--------|-------|---------|
| `README.md` | 1 | Test docs |
| `__init__.py` | 1 | Module init |
| `api/` | 3 | API tests |
| `architecture/` | 5 | Arch tests |
| `chaos/` | 19 | Chaos tests |
| `chaos_lite/` | 1 | Light chaos |
| `conftest.py` | 1 | **MAIN FIXTURES** | 1977 B |
| `db/` | 2 | DB tests |
| `degradation/` | 1 | Degradation tests |
| `e2e/` | 6 | E2E tests |
| `factories/` | 1 | Factory folder |
| `factories.py` | 1 | **MAIN FACTORIES** | 9194 B |
| `fakes.py` | 1 | Fakes | 8094 B |
| `fixtures/` | 11 | Fixtures |
| `infrastructure/` | 6 | Infra tests |
| `invariants/` | 3 | Invariant tests |
| `load/` | 4 | Load tests |
| `locustfile.py` | 1 | Locust config |
| `production/` | 1 | Prod tests |
| `property_based/` | 1 | Property tests |
| `smoke/` | 1 | Smoke tests |
| `unit/` | 11 | Unit tests |
| `validation/` | 2 | Validation tests |

---

## SCRIPTS/ (42 items)
Operational scripts (already cleaned):
- `arch-lint.py`, `arch-reporter.py` - Architecture
- `health_check.py`, `init_db.py` - Ops
- `deploy.sh`, `pre-deploy-check.sh` - Deploy
- `k8s/` - K8s scripts | 15 items

---

## DOCS/ (19 items - Cleaned)
| File | Purpose |
|------|---------|
| `API_REFERENCE.md` | API docs |
| `AUTHENTICATION.md` | Auth guide |
| `CHANGELOG.md` | Changes |
| `CONTRIBUTING.md` | Contributing |
| `DEPLOYMENT.md` | Deployment |
| `PERFORMANCE_OPTIMIZATION.md` | Performance |
| `QUICK_START.md` | Quick start |
| `REVENUE_RECOVERY_PLAYBOOK.md` | Runbook |
| `TROUBLESHOOTING.md` | Troubleshooting |
| `adr/` | ADRs | 4 items |
| `on-call-runbook-template.md` | Template |
| `production-readiness-checklist.md` | Checklist |
| `runbooks/` | Runbooks | 4 items |

---

## K8S/ (45 items - To organize)
| Folder | Items |
|--------|-------|
| `benchmarks/` | With k6/ 12 items |
| `chaos/` | Chaos testing |
| `monitoring/` | 4 items |
| `observability/` | Observability |

---

## DATA/ (3 items)
| File | Purpose |
|------|---------|
| `bharatmarket.db` | Main SQLite |
| `demo_data.json` | Demo data |
| `vector_store.json` | Vector data |

---

## MIGRATIONS/ (7 items)
Alembic DB migrations

---

## FRONTEND/ (105 items)
Next.js app structure (will document separately)

---

## INFRASTRUCTURE/ (5 items)
Infra configs

---

## MONITORING/ (2 items)
Monitoring configs

---

## GIT FOLDERS (Hidden)
- `.git/` - Git repo
- `.github/` | 18 items - GitHub workflows

---

## TOTAL COUNT

| Category | Items |
|----------|-------|
| Root files | 27 |
| Backend | 207 |
| Tests | 84 |
| Frontend | 105 |
| Docs | 19 |
| Scripts | 42 |
| K8s | 45 |
| Config | 7 |
| Data | 3 |
| Migrations | 7 |
| Infra | 5 |
| Monitoring | 2 |
| **TOTAL** | **~553** |

---

*This is your complete inventory. Use it for recovery, understanding, and planning.*
