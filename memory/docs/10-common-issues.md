# 10 - COMMON ISSUES & KNOWN PROBLEMS

**Purpose**: Document known issues before they surprise you during reorganization  
**Created**: April 3, 2026

---

## Critical Issues (Fix During Reorganization)

### Issue #1: Duplicate DB Handling
**Severity**: 🔴 CRITICAL  
**Location**: 
- `backend/db/` (7 items)
- `services/db.py`
- `services/db_models.py`

**Problem**: Three places doing the same thing
- `backend/db/session.py` → get_session()
- `services/db.py` → duplicate session management
- `services/db_models.py` → duplicate models

**Solution**: Merge into `backend/core/db/`
```
backend/db/ + services/db.py + services/db_models.py
→ backend/core/db/
   ├── base.py
   ├── session.py
   ├── connection.py
   ├── models.py (merged)
   └── vector.py
```

---

### Issue #2: Duplicate Cache Services
**Severity**: 🔴 CRITICAL  
**Location**:
- `services/cache_manager.py` (16028 B)
- `services/ai_cache.py` (11245 B)
- `services/prediction_cache.py` (15633 B)

**Problem**: Three cache managers using same Redis
- Overlapping functionality
- No single source of truth
- Wasted memory

**Solution**: Merge into `backend/core/cache/`
```
services/cache_manager.py → core/cache/manager.py
services/ai_cache.py → core/cache/ai_cache.py
services/prediction_cache.py → core/cache/prediction_cache.py
# OR unify into single CacheManager
```

---

### Issue #3: Inconsistent Service Naming
**Severity**: 🟡 HIGH  
**Examples**:
- ✅ `email_service.py`, `search_service.py` (with _service)
- ❌ `ab_testing.py`, `batch_processor.py` (without _service)
- ❌ `analytics_store.py` (store, not service)

**Problem**: Hard to know what a file does by name

**Solution**: Standardize naming in new domain structure
```
Domain naming:
├── campaign/
│   ├── service.py (main service)
│   ├── budget.py (sub-service)
│   └── ab_testing.py (feature)
```

---

### Issue #4: Scattered Middleware
**Severity**: 🟡 HIGH  
**Location**:
- `backend/api/middleware/` (1 item - underused)
- `backend/api/middleware.py` (12728 B)
- `backend/api/body_buffer_middleware.py` (2096 B)
- `backend/api/security_middleware.py` (9372 B)
- `backend/middleware/` (4 items)

**Problem**: Middleware in 4 places

**Solution**: Consolidate into `backend/api/middleware/`
```
All middleware files → backend/api/middleware/
├── __init__.py
├── cache_control.py (from middleware.py)
├── security.py (from security_middleware.py)
├── body_buffer.py (from body_buffer_middleware.py)
├── cors.py (existing)
└── logging.py (existing)
```

---

### Issue #5: Examples Mixed with Production
**Severity**: 🟡 HIGH  
**Location**:
- `backend/api/demo.py` (4148 B)
- `backend/api/routes/cache_examples.py` (6319 B)
- `backend/api/routes/routing_examples.py` (11146 B)

**Problem**: Example code in production paths
- Confuses new developers
- Could accidentally deploy examples
- Clutters production codebase

**Solution**: Move to `examples/` folder
```
backend/api/demo.py → examples/api/demo.py
backend/api/routes/cache_examples.py → examples/api/cache_examples.py
backend/api/routes/routing_examples.py → examples/api/routing_examples.py
```

---

### Issue #6: Root Directory Clutter
**Severity**: 🟡 MEDIUM  
**Files**:
- `docker-compose.yml`, `docker-compose.test.yml`, `docker-compose.integration.yml`, `docker-compose.override.yml`
- `.env`, `.env.example`, `.env.production.example`
- `netlify.toml`, `render.yaml`, `vercel.json`
- `pytest.ini`, `.coveragerc`, `alembic.ini`

**Problem**: 27 files at root = cognitive overload

**Solution**: Organize by category
```
root/
├── docker-compose.yml (keep main)
└── deploy/
    ├── compose/
    │   ├── test.yml
    │   ├── integration.yml
    │   └── override.yml
    └── configs/
        ├── netlify.toml
        ├── render.yaml
        └── vercel.json
```

---

### Issue #7: Tiny Test Folders
**Severity**: 🟡 MEDIUM  
**Folders with 1 item**:
- `tests/chaos_lite/` (1)
- `tests/degradation/` (1)
- `tests/property_based/` (1)
- `tests/smoke/` (1)

**Problem**: Fragmented test structure

**Solution**: Merge into main folders
```
tests/chaos/ (19 items) + tests/chaos_lite/ (1 item) → tests/chaos/ (20 items)
tests/degradation/ (1) → tests/chaos/degradation_test.py
tests/property_based/ (1) → tests/property/
tests/smoke/ (1) → tests/integration/smoke/
```

---

### Issue #8: Duplicate Factories Pattern
**Severity**: 🟢 LOW  
**Location**:
- `tests/factories.py` (9194 B)
- `tests/factories/` (1 item folder)

**Problem**: Both exist - confusing

**Solution**: Merge into fixtures/
```
tests/factories.py → tests/fixtures/factories.py
tests/factories/ → tests/fixtures/factories/
# Or keep as tests/fixtures/
```

---

## Non-Critical Issues (Can Wait)

### Issue #9: Large Services Files
**Severity**: 🟢 LOW  
**Files over 20KB**:
- `analytics_store.py` (55140 B)
- `auto_optimizer.py` (38119 B)
- `db_models.py` (30630 B)
- `persistence.py` (26249 B)
- `competitive_intelligence.py` (34073 B)
- `timegpt_service.py` (21016 B)
- `self_healing.py` (25037 B)

**Note**: These are large but not necessarily bad
- May need refactoring later
- Don't split during reorganization

---

### Issue #10: Unused Services (Potentially)
**Check if these are actually used**:
- `adversarial_shield.py` (4724 B)
- `chaos_controller.py` (2218 B)
- `sdk_generator_templates.py` (17313 B)
- `shadow_manager.py` (3879 B)
- `slo_definitions.py` (1479 B)

**Action**: Search for imports before deleting
```bash
grep -r "adversarial_shield" backend/
grep -r "chaos_controller" backend/
```

---

## Import Issues to Watch

### Circular Import Risk
**High Risk Areas**:
1. `prediction_service.py` ↔ `prediction_orchestrator.py`
2. `ai_cache.py` ↔ `cache_manager.py`
3. `analytics_store.py` ↔ `intelligence_engine.py`

**Prevention**: Use dependency injection, not direct imports

---

### Relative Import Confusion
**Current State**:
```python
# Some files use:
from services.campaign_service import CampaignService

# Others use:
from backend.services.campaign_service import CampaignService
```

**Solution**: Standardize on absolute imports in new structure
```python
# New standard:
from backend.domain.campaign.service import CampaignService
```

---

## Configuration Issues

### Issue: Multiple Config Loaders
**Location**:
- `config/settings.py` (16865 B) - **PRIMARY**
- `services/config_loader.py` (3466 B) - **DEPRECATED?**

**Problem**: Two ways to load config

**Solution**: Use settings.py only, delete config_loader.py

---

### Issue: Constants Scattered
**Location**: `services/constants.py` (1342 B)

**Problem**: Constants in services/ folder

**Solution**: Move to `backend/core/constants.py`

---

## Database Issues

### Issue: Vector Store Split
**Location**:
- `backend/db/vector_store.py`
- `services/vector_store/` (7 items)

**Problem**: Split across two locations

**Solution**: Merge into `backend/core/db/vector.py`

---

## Known Working Patterns

### ✅ Good Patterns (Keep)
1. **DI Container**: `backend/api/dependencies.py` - Well structured
2. **Domain Folder**: `backend/models/campaign/` - Good organization
3. **Route Grouping**: `backend/api/routes/campaigns/` - Good pattern
4. **Settings**: `config/settings.py` - Pydantic settings done right

### ❌ Bad Patterns (Fix)
1. **Flat services/** - 86 files, no organization
2. **Scattered middleware** - 4 locations
3. **Duplicate DB** - 3 files doing same thing
4. **Mixed examples** - Demo code in production

---

## Reorganization Impact Assessment

### High Risk (Test Thoroughly)
- DB layer merge
- Cache service merge
- DI container updates

### Medium Risk (Standard Testing)
- Service moves to domains
- Route reorganization
- Test folder merges

### Low Risk (Safe to Change)
- Example files move
- Root file organization
- Documentation updates

---

## Pre-Flight Checklist

Before starting reorganization, verify:

- [ ] All these issues are documented (✓ Done)
- [ ] Rollback procedures read and understood
- [ ] Git status is clean
- [ ] Tests currently pass (baseline)
- [ ] Backup created (this memory bank)

---

## Post-Reorganization Validation

After each phase, verify:

- [ ] No duplicate functionality remains
- [ ] All imports resolve correctly
- [ ] Tests pass
- [ ] API starts without errors
- [ ] Docker build succeeds

---

*Know your enemy. These issues will try to break your reorganization. Be prepared.*
