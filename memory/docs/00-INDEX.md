# PROJECT MEMORY BANK - BharatMarket AI

**Purpose**: Complete project state snapshot before reorganization.  
**Created**: April 3, 2026  
**Use Case**: Recovery, rollback, understanding dependencies, future modifications

---

## Quick Reference

- **Project Root**: `e:\MBA CSE project\bharatmarket-ai`
- **Current Phase**: Pre-reorganization documentation
- **Files Documented**: ~400+ files
- **Last Full Backup**: Before cleanup (580+ items deleted)

---

## Documentation Index

| Document | Purpose |
|----------|---------|
| `01-complete-file-inventory.md` | Every file in project with location |
| `02-backend-dependencies.md` | Import chains and service dependencies |
| `03-database-schema.md` | All models and DB relationships |
| `04-api-routes-mapping.md` | Endpoint to service mapping |
| `05-environment-config.md` | All env vars and config files |
| `06-test-structure.md` | Test organization and coverage |
| `07-frontend-structure.md` | Next.js app structure |
| `08-reorganization-plan.md` | Migration steps (from plans/) |
| `09-rollback-procedures.md` | How to recover from mistakes |
| `10-common-issues.md` | Known issues and fixes |

---

## Critical Safety Info

### Before ANY Modification:
1. Check this memory bank
2. Verify dependencies in `02-backend-dependencies.md`
3. Confirm no circular imports will break
4. Run tests after each change

### Recovery Checkpoints:
- **Git**: All changes tracked via `git status`
- **This Memory**: Current state fully documented
- **Dependencies**: Mapped in section 2

---

## Project Stats (Current State)

```
Total Items: ~400 files/folders
Backend Services: 86 files (pre-domain split)
API Routes: 33 items
Tests: 84 items
Frontend: 105 items
K8s: 45 items
Docs: 19 items
Scripts: 42 items
```

---

## Emergency Contacts (Files)

If reorganization breaks something, check:
1. `backend/api/main.py` - App entry point
2. `backend/api/dependencies.py` - DI container
3. `config/settings.py` - Configuration source
4. `tests/conftest.py` - Test fixtures

---

*This memory bank is your insurance policy. Document everything before changing anything.*
