# 02 - BACKEND DEPENDENCIES & IMPORT CHAINS

**Purpose**: Map every import relationship to avoid breaking changes during reorganization  
**Snapshot Date**: April 3, 2026

---

## Critical Import Chains

### Entry Point Chain
```
main.py
├── dependencies.py (DI container)
│   ├── services/* (all services imported)
│   ├── db/* (database)
│   └── config/settings.py
├── routes/* (all routes)
│   └── Each route imports specific services
├── middleware/*
└── lifespan.py
```

### Database Import Chain
```
backend/db/
├── base.py → SQLAlchemy Base
├── connection.py → get_db_connection()
├── session.py → get_session(), SessionLocal
├── models.py → All SQLAlchemy models
└── queries.py → Raw SQL helpers

services/db.py → **DUPLICATE - imports similar things**
services/db_models.py → **DUPLICATE - models here too**
```

### Configuration Import Chain
```
config/settings.py
├── pydantic Settings
├── .env vars
├── cities.yaml
└── festivals.yaml

api/dependencies.py → imports settings
services/config_loader.py → **DUPLICATE** - also loads config
```

---

## Service Dependencies (Pre-Reorganization)

### Campaign Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `ab_testing.py` | db, models | routes/campaigns |
| `auto_optimizer.py` | db, ai | routes/optimization |
| `budget_manager.py` | db | routes/budget |
| `campaign_conversion_tracker.py` | db | routes/analytics |
| `campaign_critic.py` | ai | routes/campaigns |
| `order_service.py` | db | routes/campaigns |

### AI Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `gemini_service.py` | - | prediction, llm_guardrails |
| `llm_guardrails.py` | gemini_service | api/routes |
| `ai_cache.py` | redis | llm services |
| `ai_governance.py` | - | api/routes |
| `hallucination_detector.py` | - | evaluation |
| `prompt_optimizer.py` | - | ai routes |
| `evaluation.py` | - | api/routes |
| `checkpointer.py` | db | ai workflows |
| `rag_chroma.py` | chroma | search |
| `graphrag.py` | neo4j | search |
| `graphrag_vector.py` | chroma | search |
| `red_team_agent.py` | - | security |
| `semantic_firewall.py` | - | guardrails |
| `context_sanitizer.py` | - | guardrails |
| `drift_monitor.py` | - | monitoring |
| `llm_cost_tracker.py` | - | observability |
| `quality_judge.py` | - | evaluation |

### Prediction Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `prediction_service.py` | timegpt | api/routes/predictions |
| `prediction_orchestrator.py` | prediction_service, db | api/routes |
| `timegpt_service.py` | - | prediction_service |
| `forecast_accuracy_tracker.py` | db | analytics |
| `prediction_cache.py` | redis | prediction |
| `indian_market_calibration.py` | - | prediction |

### Privacy Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `consent_manager.py` | db | api/routes/privacy |
| `data_principal_rights.py` | db | api/routes/privacy |
| `data_protection.py` | - | privacy routes |
| `breach_notification.py` | email_service | privacy routes |

### Analytics Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `analytics_store.py` | db, cache | api/routes/analytics |
| `competitive_intelligence.py` | - | routes/competitive |
| `intelligence_engine.py` | ai | routes/analytics |
| `segmentation_service.py` | db | routes/segments |
| `data_quality.py` | - | analytics |
| `search_service.py` | db, vector | routes/search |
| `graph_attribution.py` | neo4j | routes/attribution |

### Communication Domain Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `email_service.py` | - | breach_notification |
| `webhook_service.py` | - | api/routes/webhooks |
| `whatsapp_service.py` | - | communication |

### Common/Shared Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `batch_processor.py` | - | analytics, prediction |
| `background_tasks.py` | - | api/main |
| `self_healing.py` | - | common |

### Core Infrastructure Services
| Service | Imports From | Imported By |
|---------|--------------|-------------|
| `cache_manager.py` | redis | many services |
| `auth_security.py` | - | api/middleware |
| `idempotency.py` | db | api/middleware |
| `performance_monitor.py` | - | observability |
| `persistence.py` | db | services |
| `lineage_tracker.py` | db | observability |
| `observability.py` | - | api |
| `secrets_manager.py` | - | services |
| `shadow_manager.py` | - | testing |
| `sqlite_pool.py` | - | db |
| `db_routing.py` | db | routing |
| `clients.py` | - | external |
| `input_validation.py` | - | api |
| `validation.py` | - | api |
| `config_loader.py` | config | **DEPRECATED** |
| `constants.py` | - | many |
| `lazy_loaders.py` | - | services |
| `glitchtip_config.py` | - | observability |
| `chaos_controller.py` | - | testing |
| `slo_definitions.py` | - | monitoring |
| `adversarial_shield.py` | - | security |

---

## Cross-Cutting Dependencies

### Redis Cache Chain
```
redis (external)
├── cache_manager.py
├── ai_cache.py
├── prediction_cache.py
└── analytics_store.py
```

### Database Chain
```
backend/db/
├── session.py → get_session()
├── models.py → SQLAlchemy models
└── connection.py → connections

Used by:
├── services/* (via dependencies.py)
├── api/routes/*
└── tests/conftest.py
```

### External Services Chain
```
External APIs
├── gemini_service.py → Google Gemini
├── timegpt_service.py → TimeGPT
├── email_service.py → Email provider
├── whatsapp_service.py → WhatsApp API
└── webhook_service.py → Webhook endpoints
```

---

## Route-to-Service Mapping

| Route File | Services Used |
|------------|----------------|
| `analytics.py` | analytics_store, search_service |
| `attribution.py` | graph_attribution, attribution_service |
| `campaigns/*.py` | campaign_*, order_service, auto_optimizer |
| `emails.py` | email_service |
| `evaluation.py` | evaluation, quality_judge |
| `forecasting.py` | prediction_service, timegpt_service |
| `optimization.py` | auto_optimizer, budget_manager |
| `predictions.py` | prediction_service, prediction_orchestrator |
| `privacy.py` | consent_manager, data_principal_rights, data_protection |
| `search.py` | search_service, graphrag, graphrag_vector |
| `segments.py` | segmentation_service |
| `webhooks.py` | webhook_service |

---

## Testing Dependencies

### Test Factories Chain
```
tests/
├── conftest.py → fixtures, test client
├── factories.py → Model factories
├── fakes.py → Mock services
└── fixtures/ → Shared fixtures

Used by:
├── unit/*
├── integration/*
└── e2e/*
```

---

## Dangerous Circular Dependencies

### Known Issues
1. **services/db.py ↔ backend/db/**
   - Both define DB utilities
   - Merge carefully

2. **ai_cache.py ↔ cache_manager.py**
   - Both use Redis
   - May have overlapping functionality

3. **prediction_service ↔ prediction_orchestrator**
   - Orchestrator calls service
   - Service may call back for batching

---

## Safe Migration Order

Based on dependency analysis:

1. **Phase 1**: Merge DB layer (lowest dependency)
2. **Phase 2**: Merge Cache layer (second lowest)
3. **Phase 3**: Move leaf services (no dependents)
4. **Phase 4**: Move services with few dependents
5. **Phase 5**: Move core services (many dependents)

### Leaf Services (Safe to move first):
- `adversarial_shield.py`
- `constants.py`
- `clients.py`
- `input_validation.py`
- `validation.py`
- `llm_cost_tracker.py`
- `drift_monitor.py`
- `quality_judge.py`

### High-Impact Services (Move last):
- `dependencies.py` (DI container)
- `cache_manager.py`
- `auth_security.py`
- `batch_processor.py`
- `background_tasks.py`

---

## Import Patterns to Maintain

### Good Patterns (Keep):
```python
# From dependencies.py
from api.dependencies import get_db, get_cache

# From config
from config.settings import get_settings

# Domain imports (after reorg)
from domain.ai import gemini_service
from domain.prediction import prediction_service
```

### Bad Patterns (Fix):
```python
# Direct service imports from everywhere
from services import gemini_service  # Will break

# Duplicate config loading
from services.config_loader import load_config  # Use settings.py instead
```

---

## Recovery Checklist

If imports break after reorganization:
1. Check this dependency map
2. Verify `__init__.py` files have correct exports
3. Check for circular imports
4. Update `api/dependencies.py` if needed
5. Run `python -c "from backend.api.main import app"` to test

---

*This dependency map is your safety net. Don't move files without checking their dependencies.*
