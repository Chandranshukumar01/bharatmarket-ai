# 09 - ROLLBACK & RECOVERY PROCEDURES

**Purpose**: Emergency procedures if reorganization breaks something  
**Created**: April 3, 2026  
**WARNING**: Read this BEFORE making changes

---

## Pre-Change Safety Checklist

### Before ANY File Move:
- [ ] Check `01-complete-file-inventory.md` for file location
- [ ] Check `02-backend-dependencies.md` for import chains
- [ ] Run `git status` to see current state
- [ ] Run tests: `pytest tests/unit -x`
- [ ] Commit current state: `git commit -m "Pre-reorg checkpoint"`

---

## Emergency Recovery Procedures

### Scenario 1: Import Errors After Moving Files

**Symptoms**: `ModuleNotFoundError`, `ImportError`

**Recovery Steps**:
```bash
# 1. Check what broke
python -c "from backend.api.main import app"

# 2. Find the missing import
grep -r "from services.old_module" backend/
grep -r "import old_module" backend/

# 3. Fix options:
# Option A: Update imports to new location
sed -i 's/from services.old/from domain.campaign.old/g' backend/api/routes/*.py

# Option B: Add re-export in __init__.py
echo "from .new_location import *" >> backend/services/__init__.py

# 4. Test again
python -c "from backend.api.main import app"
```

**Prevention**:
- Always use `git mv` instead of `mv` (preserves history)
- Update imports immediately after move
- Add `__init__.py` exports

---

### Scenario 2: Database Connection Failures

**Symptoms**: `SQLAlchemy Error`, `Connection refused`, `Pool timeout`

**Recovery Steps**:
```bash
# 1. Check if DB layer files exist
ls backend/core/db/  # Should have: base.py, session.py, connection.py

# 2. If missing, restore from git
git checkout HEAD -- backend/db/
git checkout HEAD -- services/db.py  # if still needed

# 3. Verify imports in dependencies.py
python -c "from backend.api.dependencies import get_db"

# 4. Test DB connection
python -c "
from backend.db.session import get_session
import asyncio
async def test():
    async for session in get_session():
        print('DB OK')
asyncio.run(test())
"
```

---

### Scenario 3: Circular Import Errors

**Symptoms**: `ImportError: cannot import name`, `partially initialized module`

**Common Causes**:
- `domain/campaign/__init__.py` imports `domain/ai/`
- `domain/ai/__init__.py` imports `domain/campaign/`

**Recovery Steps**:
```python
# Fix: Use lazy imports in __init__.py
# BAD:
from .service import CampaignService  # Immediate import

# GOOD:
def get_campaign_service():
    from .service import CampaignService  # Lazy import
    return CampaignService()
```

**Prevention**:
- Don't import between domains in `__init__.py`
- Use dependency injection instead of direct imports
- Keep domain boundaries strict

---

### Scenario 4: Tests Failing After Reorganization

**Symptoms**: `pytest` fails, fixtures not found

**Recovery Steps**:
```bash
# 1. Run specific test to see error
pytest tests/unit/test_campaign.py -v

# 2. Check fixture imports
grep -r "from tests.factories" tests/
grep -r "from services" tests/

# 3. Update test imports
sed -i 's|from services|from backend.domain|g' tests/unit/*.py

# 4. Check conftest.py fixtures
python -c "from tests.conftest import *"

# 5. If factories moved:
sed -i 's|from tests.factories|from tests.fixtures.factories|g' tests/unit/*.py
```

---

### Scenario 5: Docker Build Fails

**Symptoms**: `docker-compose up` fails, `ModuleNotFoundError`

**Recovery Steps**:
```bash
# 1. Check if paths in Dockerfile are correct
cat Dockerfile | grep COPY

# 2. Rebuild without cache
docker-compose down
docker-compose build --no-cache

# 3. If still failing, check docker-compose paths
cat docker-compose.yml | grep -A5 volumes

# 4. Restore original docker files if needed
git checkout HEAD -- Dockerfile
git checkout HEAD -- docker-compose.yml
```

---

### Scenario 6: API Routes Not Working

**Symptoms**: 404 errors, endpoints missing

**Recovery Steps**:
```bash
# 1. Check if routes are registered
python -c "
from backend.api.main import app
for route in app.routes:
    print(route.path)
"

# 2. If routes missing, check imports in main.py
grep -r "from api.routes" backend/api/main.py

# 3. Restore routes folder
git checkout HEAD -- backend/api/routes/

# 4. Re-check route registration
```

---

### Scenario 7: Configuration Not Loading

**Symptoms**: `AttributeError: 'Settings' object has no attribute`, `.env` not read

**Recovery Steps**:
```bash
# 1. Check settings file exists
ls backend/core/config/settings.py  # or config/settings.py

# 2. Check .env file
ls .env

# 3. Test settings loading
python -c "from config.settings import get_settings; print(get_settings().postgres_url)"

# 4. If config moved, update imports
sed -i 's|from config|from backend.core.config|g' backend/api/main.py
```

---

## Git Recovery Commands

### Undo Last Commit (if it broke things)
```bash
# Soft reset (keep changes)
git reset --soft HEAD~1

# Hard reset (discard changes) - DANGEROUS
git reset --hard HEAD~1
```

### Restore Specific File
```bash
# Restore from last commit
git checkout HEAD -- backend/api/main.py

# Restore from specific commit
git checkout abc123 -- backend/services/
```

### See What Changed
```bash
# Files changed
git status

# Detailed diff
git diff backend/api/main.py

# What was in previous version
git show HEAD:backend/api/main.py
```

---

## Test Recovery Commands

### Run Tests Safely
```bash
# Stop on first failure
pytest tests/unit -x

# Specific test file
pytest tests/unit/test_campaign.py -v

# Skip problematic tests
pytest tests/unit --ignore=tests/unit/broken_test.py

# Run with warnings as errors
pytest tests/unit -W error
```

### Fix Test Imports
```bash
# Mass replace in tests
find tests/ -name "*.py" -exec sed -i 's|from services|from backend.domain|g' {} \;

# Update fixture imports
find tests/ -name "*.py" -exec sed -i 's|from tests.factories|from tests.fixtures.factories|g' {} \;
```

---

## Full Project Reset (Nuclear Option)

**WARNING**: Only if everything is broken

```bash
# 1. Save your changes
git stash

# 2. Reset to last known good state
git log --oneline -5  # Find good commit
git reset --hard abc123  # Replace with good commit

# 3. Or restore from origin
git fetch origin
git reset --hard origin/main

# 4. Rebuild everything
docker-compose down -v
docker-compose up --build

# 5. Restore your stashed changes (if needed)
git stash pop
```

---

## Common Quick Fixes

### Fix 1: Missing __init__.py
```bash
touch backend/domain/__init__.py
touch backend/domain/campaign/__init__.py
# etc.
```

### Fix 2: Import Path Issues
```python
# In backend/domain/campaign/__init__.py
from .service import CampaignService
from .models import Campaign

__all__ = ['CampaignService', 'Campaign']
```

### Fix 3: Dependency Injection Broken
```python
# In backend/api/dependencies.py
# Update imports after reorganization
from backend.domain.campaign.service import CampaignService
from backend.domain.ai.gemini_service import GeminiService
# etc.
```

### Fix 4: Settings Not Found
```python
# Add to backend/core/config/__init__.py
from .settings import get_settings, Settings

__all__ = ['get_settings', 'Settings']
```

---

## Validation Checklist After Changes

### Immediate Check (30 seconds)
```bash
python -c "from backend.api.main import app; print('✓ Imports OK')"
```

### Quick Test (2 minutes)
```bash
pytest tests/unit -x --tb=short
```

### Full Validation (5 minutes)
```bash
# 1. Imports
echo "Testing imports..."
python -c "from backend.api.main import app"
python -c "from backend.api.dependencies import get_db, get_cache"
python -c "from config.settings import get_settings"

# 2. Database
echo "Testing DB..."
python -c "from backend.db.session import get_session"

# 3. Services
echo "Testing services..."
python -c "from backend.services.cache_manager import CacheManager"

# 4. API
echo "Testing API..."
python -c "from backend.api.routes import campaigns"

echo "✓ All checks passed"
```

---

## Emergency Contacts (Files to Check)

If everything breaks:
1. `backend/api/main.py` - Entry point
2. `backend/api/dependencies.py` - DI container
3. `config/settings.py` - Configuration
4. `backend/db/session.py` - Database
5. `tests/conftest.py` - Test setup

---

## Before You Start Checklist

- [ ] Read this entire file
- [ ] Understand the rollback procedures
- [ ] Have git status clean (or committed)
- [ ] Run full test suite and note current state
- [ ] Have this file open during reorganization
- [ ] Commit after EACH phase, not just at end

---

*Hope for the best, prepare for the worst. This is your insurance policy.*
