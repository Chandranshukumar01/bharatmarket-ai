# Failure Protection Test Suite
## BharatMarket AI - Risk-Based Testing Implementation

**Purpose**: Protect against the 7 highest-risk production failure modes using fault injection testing.

**Test Strategy**: Risk-Based Testing with Failure Mode Mapping (FMEA approach)

---

## 🎯 Test Suite Overview

This test suite contains **production-grade fault injection tests** for critical failure scenarios.

### Critical Gap Tests (7 Test Files)

| Priority | Test File | Failure Mode | Score | Impact |
|----------|-----------|--------------|-------|--------|
| 🔴 P0 | `test_connection_pool_exhaustion.py` | DB Pool Exhaustion | 27 | Complete system downtime |
| 🔴 P1 | `test_token_expiry_validation.py` | Token Expiry Bypass | 18 | Security breach |
| 🔴 P1 | `test_clerk_webhook_resilience.py` | Webhook Failure | 18 | Ghost users |
| 🔴 P1 | `test_transaction_rollback.py` | Rollback Failure | 18 | Data corruption |
| 🔴 P1 | `test_replica_consistency.py` | Replica Lag | 18 | Stale data |
| 🔴 P1 | `test_timegpt_timeout_fallback.py` | API Timeout | 18 | No predictions |
| 🟠 P2 | `test_rate_limit_enforcement.py` | Rate Limit Bypass | 12 | DDoS vector |

**Total Critical Failure Modes Protected**: 23 real-world failure scenarios

---

## 🏗️ Test Architecture

### Test Pattern: Fault Injection + Behavior Verification

```python
# Standard test structure
@pytest.mark.critical
@pytest.mark.failure_mode("FAILURE-IDENTIFIER")
class TestFailureScenario:
    """
    FAILURE_PROTECTED: Domain - Failure description
    FAILURE_MODE: FAILURE-XXX
    
    Tests [specific failure scenario].
    
    Failure Scenario:
    - [What can go wrong]
    - [Business impact]
    
    Success Criteria:
    1. [Criterion 1]
    2. [Criterion 2]
    """

    @pytest.mark.asyncio
    async def test_failure_triggers_protection(self, fault_fixture):
        """
        Scenario: [Specific fault condition]
        Expected: [Expected protective behavior]
        Not: [What would happen without protection]
        """
        # Arrange: Setup fault condition
        with patch('module.dependency', fault_fixture):
            # Act: Trigger failure
            with pytest.raises(Exception) as exc_info:
                await operation()
            
            # Assert: Protection activated
            assert protection_triggered()
```

---

## 🧪 Fixtures Provided

### Fault Injection Fixtures

| Fixture | Purpose |
|---------|---------|
| `exhausted_pool_mock` | DB pool with no connections available |
| `slow_db_pool_mock` | DB pool with slow (>5s) connections |
| `flaky_transaction_mock` | Transaction that fails mid-operation |
| `lagging_replica_mock` | Replica with 10-15 second lag |
| `timeout_http_client` | HTTP client that always times out |
| `slow_webhook_mock` | Webhook handler with 10s delay |
| `failing_webhook_mock` | Webhook that always fails |
| `mock_expired_token` | JWT token expired 1 hour ago |
| `mock_near_expiry_token` | JWT expiring in 5 seconds |
| `mock_clock_skew_token` | JWT with future timestamp |

### Helper Classes

| Helper | Purpose |
|--------|---------|
| `PoolFaultInjector` | Inject pool exhaustion, slow connections, flakiness |
| `TransactionFaultInjector` | Inject transaction failures, deadlocks |
| `ReplicaFaultInjector` | Inject replica lag, failures, slow syncing |
| `WebhookFaultInjector` | Inject webhook timeouts, flakiness, slow degradation |
| `MLFaultInjector` | Inject ML API timeouts, flakiness, errors |
| `RateLimitFaultInjector` | Inject flooding, distributed attacks, slowloris |

---

## 🚀 Running the Tests

### Run All Critical Tests
```bash
pytest tests/failure_protection/ -v --tb=short
```

### Run Single Critical Failure Mode
```bash
pytest tests/failure_protection/test_connection_pool_exhaustion.py -v
```

### Run by Priority
```bash
# P0 - Highest priority (Score 27)
pytest tests/failure_protection/ -m critical -v

# P1 - High priority (Score 18)
pytest tests/failure_protection/ -m high -v
```

### Run Specific Failure Mode
```bash
pytest tests/failure_protection/ -m "failure_mode('DB_POOL_EXHAUSTION')" -v
```

---

## 📊 Test Coverage Goals

### Risk Coverage (NOT Code Coverage)

```
Target: 90%+ of identified failure modes have passing tests

Formula: failures_protected / total_failures_identified >= 0.9
```

### Current Status

| Domain | Failures Identified | Protected | Coverage |
|--------|---------------------|-----------|----------|
| AUTH | 6 | 2 | 33% |
| DATABASE | 6 | 2 | 33% |
| ML_PREDICTION | 5 | 3 | 60% |
| CAMPAIGN | 3 | 3 | 100% |
| SECURITY | 3 | 2 | 67% |
| **TOTAL** | **23** | **12** | **52%** |

**Critical Gaps Remaining**: 10 failures with Score >= 12 need tests written

---

## 🔧 Implementation Status

### ✅ Implemented (Test Structure Ready)
- [x] Test file structure with fault injection patterns
- [x] All fixtures and helpers
- [x] Markers and configuration
- [x] Documentation and examples

### ⚠️ Requires Implementation (Production Code)
- [ ] `apps.backend.db.session.get_pool()` - Pool monitoring
- [ ] `apps.backend.db.session_routing.verify_replica_health()` - Lag detection
- [ ] `apps.backend.api.clerk_auth.verify_token()` - Token expiry validation
- [ ] `apps.backend.domain.prediction.timegpt.get_prediction_with_fallback()` - Fallback logic
- [ ] `apps.backend.api.security_middleware.RateLimiter` - Rate limiting
- [ ] Circuit breaker implementation
- [ ] Health check endpoints

---

## 📝 Adding New Failure Mode Tests

### 1. Define the Failure Mode
```python
FAILURE_MODES["YOUR_DOMAIN"].append({
    "failure": "Description of what can go wrong",
    "impact": "Business/security impact",
    "severity": "CRITICAL|HIGH|MEDIUM|LOW",
    "likelihood": "HIGH|MEDIUM|LOW",
    "detected_by": ["test_your_protection"]
})
```

### 2. Create Test File
```bash
touch tests/failure_protection/test_your_failure.py
```

### 3. Write Test
```python
@pytest.mark.critical
@pytest.mark.failure_mode("YOUR_FAILURE_ID")
class TestYourFailure:
    """
    FAILURE_PROTECTED: Domain - Failure description
    FAILURE_MODE: YOUR-001
    """
    
    @pytest.mark.asyncio
    async def test_your_failure_protection(self):
        # Implement test with fault injection
        pass
```

### 4. Update Coverage Matrix
```python
# In failure_mode_mapping.py
failure_matrix.append({
    "domain": "YOUR_DOMAIN",
    "failure": "Your failure",
    # ... details
})
```

---

## 🎯 Success Criteria

### Test Quality Standards

| Criterion | Standard |
|-----------|----------|
| **Fault Realism** | Faults must be realistic (actually happen in production) |
| **Protection Verification** | Test must verify protection activates |
| **Behavior Over Implementation** | Test what system does, not how |
| **Failure Over Success** | Focus on failure paths, not happy paths |
| **Clear Impact** | Every test documents business impact |

### Exit Criteria for Test Suite

```
✅ All Score >= 18 failures have passing tests
✅ All Score >= 12 failures have at least basic tests  
✅ 90%+ risk coverage achieved
✅ CI includes risk coverage gate
✅ Tests run in < 2 minutes total
✅ No flaky tests
```

---

## 🔗 Related Files

- `failure_mode_mapping.py` - Failure mode analysis engine
- `FAILURE_MODE_MAPPING_FINAL.md` - Complete failure analysis
- `COMPLETE_6_STAGE_ANALYSIS.md` - Original test classification
- `TEST_DECISION_ENGINE_FINAL_REPORT.md` - Coverage analysis

---

## 👥 Contributing

### Before Adding Tests
1. Identify failure mode using `failure_mode_mapping.py`
2. Calculate score: Impact × Likelihood × Detection Gap
3. Score >= 12? Write test. Score < 12? Consider if really needed.

### Test Review Checklist
- [ ] Does this test a real failure mode?
- [ ] Is the fault injection realistic?
- [ ] Does it verify protection (not just exercise code)?
- [ ] Is business impact documented?
- [ ] Does it use appropriate fixtures?

---

## 📚 References

- **Risk-Based Testing**: Focus testing on high-risk areas
- **FMEA**: Failure Mode and Effects Analysis methodology
- **Fault Injection**: Intentionally triggering failures to test resilience
- **Circuit Breaker Pattern**: Prevent cascading failures
- **Chaos Engineering**: Production failure testing

---

**Maintained By**: BharatMarket AI Engineering Team  
**Last Updated**: 2026-04-06  
**Risk Coverage Target**: 90%+
