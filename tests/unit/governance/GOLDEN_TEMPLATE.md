# Golden Template - Behavior-Based Test Architecture

## Test Results
```
pytest tests/unit/governance/ -v
=========================
44 passed in 2.93s
```

## Constraints Enforced
| Constraint | Target | Actual |
|------------|--------|--------|
| Lines per file | ≤150 | 60-120 lines |
| Tests per file | ≤10 | 3-8 tests |
| Runtime | <30s | 2.93s |
| DB access | ZERO | ✅ |
| Network calls | ZERO | ✅ |

## File Structure (11 files, 44 tests)

```
tests/unit/governance/
├── __init__.py                          (package marker)
├── conftest.py                          (shared fixtures, NO external deps)
├── test_policy_initialization.py        (4 tests - Policy creation)
├── test_policy_validation.py            (6 tests - Rule validation)
├── test_engine_lifecycle.py             (5 tests - Engine init/registration)
├── test_access_decisions.py             (4 tests - Allow/deny logic)
├── test_rbac.py                         (5 tests - Role-based access)
├── test_compliance_reporting.py         (4 tests - Report generation)
├── test_audit_integrity.py              (4 tests - Audit trail)
├── test_violation_detection.py           (3 tests - Violation patterns)
├── test_error_handling.py               (4 tests - Error scenarios)
└── test_fallback_modes.py               (4 tests - Degradation/fallback)
```

## Key Patterns

### 1. Behavior-Focused Naming
**WRONG:**
```python
# Class-based
class TestGovernancePolicy:
    def test_policy_initialization(self): ...
```

**RIGHT:**
```python
# Behavior-based
class TestPolicyDefaultInitialization:
    """Policy initializes with sensible defaults."""
    def test_policy_has_required_fields(self): ...
    def test_policy_defaults_are_valid(self): ...

class TestPolicyCustomInitialization:
    """Policy accepts custom configuration."""
    def test_policy_accepts_custom_name_and_version(self): ...
```

### 2. Single-Behavior Tests
Each test validates ONE specific behavior:
```python
def test_admin_role_gets_full_access(self, admin_context):
    """Admin role matches full access rules."""
    # Arrange
    engine = GovernanceEngine()
    policy = GovernancePolicy(
        name="access_control",
        rules={"admin_full_access": {"condition": "...", "action": "allow"}},
    )
    engine.register_policy(policy)
    
    # Act
    decision = engine.make_decision(admin_context)
    
    # Assert
    assert decision["allowed"] is True
```

### 3. Fixtures - Zero External Deps
```python
# conftest.py
@pytest.fixture
def admin_context():
    """Admin user context for access decisions."""
    return {
        "user": {"role": "admin", "id": "admin1"},
        "resource": "sensitive_data",
        "action": "delete",
    }
```

**Rules:**
- Pure Python objects only
- No DB, no network, no file I/O
- Deterministic (no random, no time-based)

### 4. AAA Structure
```python
def test_something(self):
    """Description of behavior."""
    # Arrange - setup
    engine = GovernanceEngine()
    
    # Act - execute
    result = engine.make_decision(context)
    
    # Assert - verify
    assert result["allowed"] is True
```

### 5. Docstring Convention
```python
def test_admin_role_gets_full_access(self, admin_context):
    """Admin role matches full access rules."""
```
- One-line description
- No "test that..." prefix
- Active voice, present tense

## Replication Checklist

When applying this pattern to other modules:

- [ ] Create `tests/unit/<module>/` directory
- [ ] Create `__init__.py`
- [ ] Create `conftest.py` with pure Python fixtures
- [ ] Identify behavior axes (not classes)
- [ ] Create one file per behavior axis
- [ ] Keep each file ≤150 lines
- [ ] Keep each file ≤10 tests
- [ ] Verify zero external dependencies
- [ ] Run `pytest` to verify <30s
- [ ] Document the pattern in module README

## Files Created
- 11 test files
- 44 tests total
- 2.93s runtime
- 0 external dependencies

## Next Phase
Apply this pattern to:
1. `test_persistence_comprehensive.py` (868 lines → 6 files)
2. `test_prediction_service.py` (841 lines → 7 files)
