# Test Ownership Map - BharatMarket AI

## Final Target: 4 Layers + Markers

**Current: 444 files across 15 folders → Target: 4 layers + pytest markers**

| Folder | Files | Action | Destination |
|--------|-------|--------|-------------|
| `unit/` | 183 | **KEEP** | Core layer |
| `integration/` | 75 | **MERGE** | + services/ (127 total) |
| `services/` | 52 | **MERGE** | → `integration/` |
| `e2e/` | 36 | **KEEP** | Product flows |
| `resilience/` | 29 | **KEEP** | + chaos + degradation |
| `chaos/` | 20 | **MARKER** | `@chaos` tag |
| `degradation/` | 2 | **MARKER** | `@degradation` tag |
| `architecture/` | 7 | **KEEP** | Structure validation |
| `api/` | 7 | **SPLIT** | unit/ + integration/ |
| `invariants/` | 4 | **MOVE** | → `unit/domain/` |
| `contracts/` | 3 | **MARKER** | `@contract` tag |
| `validation/` | 3 | **DELETE** | Move to unit/ |
| `regression/` | 2 | **MARKER** | `@regression` tag |
| `smoke/` | 2 | **MARKER** | `@smoke` tag in e2e/ |
| `fixtures/` | 20 | **MOVE** | → `unit/fixtures/` |

---

## 4-Layer Target Architecture

### 1. Unit Layer (`unit/` - 183 → ~220 files)
**Purpose**: Pure logic, no external deps, <100ms per test
**Owner**: Backend developers
**Rules**:
- No DB, no network, no filesystem
- Mock all external dependencies
- Domain logic, validation, invariants

**Substructure**:
```
unit/
├── domain/          # Business logic (includes invariants/)
├── api/             # Handler logic (from api/)
├── infrastructure/  # Utils, helpers
├── fixtures/        # Test data (from fixtures/)
├── contracts/       # Contract tests (tagged @contract)
└── regression/      # Tagged @regression
```

**Merged from**:
- `invariants/` → `unit/domain/`
- `api/` tests → `unit/api/` or `integration/`
- `contracts/` → `unit/contracts/` with `@contract` marker
- `regression/` → `unit/` with `@regression` marker
- `fixtures/` → `unit/fixtures/`

### 2. Integration Layer (`integration/` - 127 → ~100 files)
**Purpose**: Cross-service wiring, real deps, <1s per test
**Owner**: System engineers
**Rules**:
- Test containers for DB/cache
- Real service calls, mock external APIs
- Service interaction only

**Merged from**:
- `integration/` (75 files - keep wiring tests)
- `services/` (52 files - merge into unified layer)
- `api/` boundary tests

### 3. E2E Layer (`e2e/` - 38 → ~30 files)
**Purpose**: Full user flows, critical paths only
**Owner**: QA / Product
**Rules**:
- Only golden paths
- <10 tests per major feature
- Smoke tests as `@smoke` marker

**Substructure**:
```
e2e/
├── golden_paths/    # Critical business flows
├── scenarios/       # Business scenarios
└── conftest.py      # Shared E2E fixtures
```

**Markers**:
- `@smoke` (from smoke/)
- `@golden` (critical paths)
- `@slow` (>5s tests)

### 4. Resilience Layer (`resilience/` - 51 → ~50 files)
**Purpose**: Failure handling, chaos, degradation
**Owner**: SRE / Platform
**Rules**:
- Circuit breakers, retries, fallbacks
- Network degradation (@degradation)
- Resource exhaustion (@chaos)

**Merged from**:
- `resilience/` (29 files)
- `chaos/` (20 files) → `@chaos` marker
- `degradation/` (2 files) → `@degradation` marker

### 5. Architecture Layer (`architecture/` - 7 files)
**Purpose**: Structural enforcement
**Owner**: Tech leads
**Rules**:
- Import validation
- Layer dependency rules

---

## Pytest Markers (Replace Folders)

Instead of folders, use markers for cross-cutting concerns:

```python
# tests/markers.py or conftest.py
import pytest

def pytest_configure(config):
    config.addinivalue_line("markers", "smoke: quick health checks")
    config.addinivalue_line("markers", "regression: regression suite")
    config.addinivalue_line("markers", "contract: API/schema contracts")
    config.addinivalue_line("markers", "chaos: chaos engineering tests")
    config.addinivalue_line("markers", "degradation: degradation tests")
    config.addinivalue_line("markers", "golden: critical business paths")
    config.addinivalue_line("markers", "slow: tests > 5s")

# Usage examples:

@pytest.mark.smoke
@pytest.mark.golden
def test_campaign_creation_e2e():
    """Smoke test for critical path"""
    pass

@pytest.mark.contract
@pytest.mark.regression  
def test_api_schema_validation():
    """API contract + regression"""
    pass

@pytest.mark.chaos
@pytest.mark.degradation
def test_circuit_breaker_under_load():
    """Chaos + degradation test"""
    pass
```

---

## Ownership Rules (Enforced by CI)

```yaml
unit/:
  allowed: [mock, no_db, no_network, fast]
  forbidden: [real_db, http_calls, slow]
  max_duration: 100ms

integration/:
  allowed: [test_containers, real_cache, mock_external]
  forbidden: [production_deps, ui_tests]
  max_duration: 1s

e2e/:
  allowed: [full_stack, critical_paths, golden]
  forbidden: [edge_cases, mock_deps, unit_tests]
  max_duration: 30s

resilience/:
  allowed: [failure_injection, chaos, timeouts]
  forbidden: [happy_path, fast_tests]
  max_duration: 10s

contracts/:
  allowed: [schema, api, backward_compat]
  forbidden: [logic, state, side_effects]
  max_duration: 500ms

architecture/:
  allowed: [import_check, dep_graph, layer_rules]
  forbidden: [runtime, logic, data]
  max_duration: 5s
```

---

## Merge/Delete/Move Plan

### DELETE (Convert to Markers)

| Folder | Files | Marker | Action |
|--------|-------|--------|--------|
| `smoke/` | 2 | `@smoke` | Move to `e2e/`, tag with `@smoke` |
| `regression/` | 2 | `@regression` | Move to `unit/`, tag with `@regression` |
| `contracts/` | 3 | `@contract` | Move to `unit/contracts/`, tag |
| `chaos/` | 20 | `@chaos` | Move to `resilience/`, tag with `@chaos` |
| `degradation/` | 2 | `@degradation` | Move to `resilience/`, tag |
| `validation/` | 3 | N/A | Delete, move unique tests to `unit/` |

### MERGE (Folder Consolidation)

| Source | Target | Files | Logic |
|--------|--------|-------|-------|
| `services/` | `integration/` | 52 | Merge into unified wiring layer |
| `invariants/` | `unit/domain/` | 4 | Domain invariants |
| `fixtures/` | `unit/fixtures/` | 20 | Test data with unit tests |
| `api/` | `unit/api/` + `integration/` | 7 | Split: handlers→unit, wiring→integration |

### KEEP (Core 4 + Architecture)

| Folder | Final | Purpose |
|--------|-------|---------|
| `unit/` | ~220 | Logic, validation, invariants, contracts |
| `integration/` | ~100 | Service wiring |
| `e2e/` | ~30 | Product flows (smoke, golden paths) |
| `resilience/` | ~50 | Chaos, degradation, failure handling |
| `architecture/` | ~7 | Structural rules |

---

## Migration: 4 Phases

### Phase 1: Create Markers (Day 1)
```python
# tests/conftest.py
def pytest_configure(config):
    markers = [
        "smoke: quick health checks",
        "regression: regression suite", 
        "contract: API contracts",
        "chaos: chaos tests",
        "degradation: degradation tests",
        "golden: critical business paths",
        "slow: long running tests"
    ]
    for marker in markers:
        config.addinivalue_line("markers", marker)
```

### Phase 2: Delete Folders → Markers (Week 1)
1. [ ] Move `smoke/` → `e2e/` + `@smoke`
2. [ ] Move `regression/` → `unit/` + `@regression`
3. [ ] Move `contracts/` → `unit/contracts/` + `@contract`
4. [ ] Move `chaos/` → `resilience/` + `@chaos`
5. [ ] Move `degradation/` → `resilience/` + `@degradation`
6. [ ] Delete `validation/` (move unique tests to `unit/`)

### Phase 3: Merge Overlapping (Week 2)
1. [ ] Merge `services/` → `integration/`
2. [ ] Merge `invariants/` → `unit/domain/`
3. [ ] Move `fixtures/` → `unit/fixtures/`
4. [ ] Split `api/` → `unit/api/` + `integration/`

### Phase 4: Clean CI (Week 3)
1. [ ] Update `pytest.ini` markers
2. [ ] Update CI to use markers instead of paths
3. [ ] Add marker-based test selection
4. [ ] Remove old folder references

---

## Final State: 4 Layers + Markers

```
tests/
├── unit/              # ~220 files | Logic, contracts, regression
├── integration/       # ~100 files | Service wiring
├── e2e/              # ~30 files | Product flows, smoke, golden
├── resilience/        # ~50 files | Chaos, degradation, failure
├── architecture/      # ~7 files | Structure rules
├── conftest.py        # Shared fixtures + markers
└── TEST_OWNERSHIP_MAP.md
```

**Total: ~407 files (from 444)**
**Folders: 5 (from 15)**
**Noise reduction: ~67%**

### Run by Layer
```bash
pytest tests/unit/ -v                    # Fast logic tests
pytest tests/integration/ -v             # Wiring tests
pytest tests/e2e/ -v                    # Product tests
pytest tests/resilience/ -v              # Failure tests
pytest tests/ -m smoke -v                # Quick health
pytest tests/ -m regression -v           # Regression suite
pytest tests/ -m golden -v               # Critical paths
pytest tests/ -m "not slow" -v           # Exclude slow
```
