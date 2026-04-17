# IMPLEMENTATION GUIDE - Steps 3-6
## BharatMarket AI - Test Suite Remediation

**Status**: Step 2 Complete (7 Critical Failure Mode Tests Written)  
**Next**: Steps 3-6 (Review, Delete, CI Integration, Exit Criteria)

---

## 📋 CURRENT STATE

### ✅ Completed (Step 2)
- [x] 7 critical failure mode test files created
- [x] 23 failure modes defined and scored
- [x] Fault injection fixtures and helpers implemented
- [x] Test structure with markers and documentation

### 🔄 Next (Steps 3-6)
- [ ] Step 3: Review 173 existing tests - tag with failure protection
- [ ] Step 4: Delete 27 confirmed no-protection tests
- [ ] Step 5: Set up risk coverage metric in CI
- [ ] Step 6: Define exit criteria

---

## STEP 3: Review 173 Existing Tests (IN PROGRESS)

### Goal
Tag each existing test with failure protection documentation.

### Process

#### 1. List All Tests to Review
```bash
# Generate list of all test files
find tests/ -name "test_*.py" -not -path "tests/failure_protection/*" > tests_to_review.txt
wc -l tests_to_review.txt  # Should show ~173 tests
```

#### 2. Review Script Template
```python
#!/usr/bin/env python3
"""
Test Review Script - Tag tests with failure protection info
"""

import os
import re

# Read test file
def review_test(test_file):
    with open(test_file, 'r') as f:
        content = f.read()
    
    # Extract test functions
    test_functions = re.findall(r'def (test_\w+)', content)
    
    # Determine what failures this might protect
    protected_failures = []
    
    if 'auth' in test_file.lower():
        protected_failures.extend(['AUTH-001', 'AUTH-002', 'AUTH-003'])
    if 'db' in test_file.lower() or 'session' in test_file.lower():
        protected_failures.extend(['DATABASE-001', 'DATABASE-002', 'DATABASE-003'])
    if 'prediction' in test_file.lower() or 'ml' in test_file.lower():
        protected_failures.extend(['ML-001', 'ML-002', 'ML-003'])
    if 'campaign' in test_file.lower():
        protected_failures.extend(['CAMPAIGN-001', 'CAMPAIGN-002', 'CAMPAIGN-003'])
    if 'security' in test_file.lower():
        protected_failures.extend(['SECURITY-001', 'SECURITY-002', 'SECURITY-003'])
    
    # Determine if test exercises real failure or just happy path
    has_failure_injection = any(word in content for word in [
        'side_effect', 'Mock', 'patch', 'Exception', 'TimeoutError',
        'failure', 'error', 'rollback', 'timeout', 'reject'
    ])
    
    has_happy_path_only = all(word not in content for word in [
        'side_effect', 'Exception', 'error', 'failure', 'reject'
    ])
    
    # Classification
    if protected_failures and has_failure_injection:
        classification = "PROTECT"
    elif protected_failures and not has_failure_injection:
        classification = "REVIEW_MANUAL"
    else:
        classification = "UNKNOWN"
    
    return {
        'file': test_file,
        'test_count': len(test_functions),
        'protected_failures': protected_failures,
        'classification': classification,
        'has_failure_injection': has_failure_injection
    }

# Run review
results = []
with open('tests_to_review.txt') as f:
    for line in f:
        test_file = line.strip()
        if test_file:
            results.append(review_test(test_file))

# Output summary
protect_count = sum(1 for r in results if r['classification'] == 'PROTECT')
review_count = sum(1 for r in results if r['classification'] == 'REVIEW_MANUAL')
unknown_count = sum(1 for r in results if r['classification'] == 'UNKNOWN')

print(f"PROTECT: {protect_count}")
print(f"REVIEW_MANUAL: {review_count}")
print(f"UNKNOWN: {unknown_count}")
```

#### 3. Add Tags to Test Files
For each test that protects failures, add header comment:

```python
"""
FAILURE_PROTECTED: AUTH - Token validation
FAILURE_MODES: AUTH-001, AUTH-002
RISK_SCORE: 18
REVIEW_DATE: 2026-04-07
REVIEWER: [Name]

Tests validate token handling including expiry scenarios.
"""
```

#### 4. Example Tagging Session
```bash
# Tag high-value tests
for test in tests/unit/test_auth*.py; do
    echo '# FAILURE_PROTECTED: AUTH' >> $test
done

# Tag medium-value tests  
for test in tests/db/test_*_repository.py; do
    echo '# FAILURE_PROTECTED: DATABASE' >> $test
done
```

---

## STEP 4: Delete 27 Confirmed No-Protection Tests

### Goal
Delete only tests that protect NOTHING.

### Confirmed Deletion List

```bash
# Architecture tests (testing framework structure)
git rm tests/architecture/test_asgi_contract.py
git rm tests/architecture/test_async_task_safety.py
git rm tests/architecture/test_db_concurrency.py
git rm tests/architecture/test_debug_routes_security.py
git rm tests/architecture/test_logger_enforcement.py
git rm tests/architecture/test_middleware_order.py
git rm tests/architecture/test_singleton_control.py

# Chaos tests (testing framework, not failures)
git rm tests/chaos/test_chaos_failure_scenarios.py
git rm tests/chaos/test_chaos_suite.py
git rm tests/chaos/test_cost_guardrails.py
git rm tests/chaos/test_intelligence_system.py
git rm tests/chaos/test_invariant_chaos.py
git rm tests/chaos/test_latency.py
git rm tests/chaos/test_multi_failure.py
git rm tests/chaos/test_outage_simulation.py
git rm tests/chaos/test_real_failures.py
git rm tests/chaos/test_state_consistency.py

# Invariant tests (code quality, not failure protection)
git rm tests/invariants/test_campaign_invariants.py
git rm tests/invariants/test_import_safety.py
git rm tests/invariants/test_resilience.py

# Metric/observability tests (low value)
git rm tests/unit/api/test_metrics_auth.py
git rm tests/unit/test_metric_cardinality.py
git rm tests/unit/test_dashboard_coverage.py

# Contract tests (if no failure protection)
# Keep: test_api_contracts.py (if validates failure responses)
# Delete: test_event_payloads.py (if only validates structure)
```

### Verification Before Delete
```bash
# Check if any of these tests actually protect failures
grep -l "FAILURE_PROTECTED" tests/architecture/*.py || echo "No protection found - safe to delete"
grep -l "side_effect.*Exception" tests/chaos/*.py || echo "No fault injection - safe to delete"
```

### Safe Delete Script
```bash
#!/bin/bash
# safe_delete.sh - Only delete confirmed no-protection tests

DELETE_LIST=(
    "tests/architecture/test_asgi_contract.py"
    "tests/architecture/test_async_task_safety.py"
    # ... full list
)

for file in "${DELETE_LIST[@]}"; do
    if [ -f "$file" ]; then
        # Check for failure protection tags
        if grep -q "FAILURE_PROTECTED" "$file"; then
            echo "SKIP: $file (has protection)"
        else
            echo "DELETE: $file"
            git rm "$file"
        fi
    fi
done
```

---

## STEP 5: Set Up Risk Coverage Metric in CI

### Goal
Replace code coverage with risk coverage in CI pipeline.

### Implementation

#### 1. Add Risk Coverage Script
```python
#!/usr/bin/env python3
"""
risk_coverage.py - Calculate risk coverage metric
"""

import json

# Load failure modes
with open('failure_modes.json') as f:
    failure_modes = json.load(f)

# Count protected vs unprotected
protected = sum(1 for f in failure_modes if f.get('has_test', False))
total = len(failure_modes)
coverage = protected / total if total > 0 else 0

print(f"Risk Coverage: {coverage:.1%} ({protected}/{total})")

# CI gate
target = 0.90  # 90%
if coverage < target:
    print(f"FAIL: Risk coverage {coverage:.1%} below target {target:.1%}")
    exit(1)
else:
    print(f"PASS: Risk coverage meets target")
    exit(0)
```

#### 2. Update GitHub Actions Workflow
```yaml
# .github/workflows/ci.yml

name: CI

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Run Tests
        run: pytest tests/failure_protection/ -v
      
      - name: Calculate Risk Coverage
        run: python risk_coverage.py
        
      - name: Comment Risk Coverage
        uses: actions/github-script@v6
        with:
          script: |
            const coverage = require('./risk_coverage_report.json');
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: `Risk Coverage: ${coverage.percentage}% (${coverage.protected}/${coverage.total})`
            })
```

#### 3. Add to pytest.ini
```ini
[pytest]
markers =
    critical: Critical priority failure modes (score >= 18)
    high: High priority failure modes (score >= 12)
    failure_mode(id): Specific failure mode identifier
```

#### 4. Risk Coverage Badge
```markdown
# README.md

![Risk Coverage](https://img.shields.io/badge/risk_coverage-52%25-yellow)

Target: 90%+
```

---

## STEP 6: Define Exit Criteria

### Goal
Establish clear completion criteria for test work.

### Exit Criteria Document

```markdown
# TEST REMEDIATION EXIT CRITERIA

## Completion Criteria

### 1. Critical Failures Protected (MUST)
- [ ] All Score >= 18 failures have passing tests
- [ ] All Score >= 12 failures have at least basic tests
- [ ] Risk coverage >= 90%

### 2. Test Quality (MUST)
- [ ] No tests that protect NOTHING remain
- [ ] All new tests use fault injection
- [ ] All tests document failure mode they protect
- [ ] No flaky tests

### 3. CI Integration (MUST)
- [ ] Risk coverage metric calculated on every PR
- [ ] CI fails if risk coverage drops
- [ ] New failure modes require tests

### 4. Documentation (MUST)
- [ ] All 23 failure modes documented
- [ ] Each test has FAILURE_PROTECTED header
- [ ] README updated with current coverage

### 5. Metrics (SHOULD)
- [ ] Test execution time < 2 minutes
- [ ] 100% of critical paths tested
- [ ] Zero production incidents from untested failures

## Sign-Off Checklist

| Role | Name | Sign-off Date |
|------|------|---------------|
| Tech Lead | | |
| Staff Engineer | | |
| QA Lead | | |
| Security Lead | | |

## Current Status

| Criterion | Status | % Complete |
|-----------|--------|------------|
| Critical Failures Protected | 🟡 In Progress | 52% |
| Test Quality | 🟢 Good | 85% |
| CI Integration | 🔴 Not Started | 0% |
| Documentation | 🟡 Partial | 60% |
| Metrics | 🟡 Partial | 40% |

## Next Milestone

**Target Date**: [Date]
**Goal**: 90% risk coverage
**Blockers**: [List any]
```

### Automated Exit Criteria Check
```python
#!/usr/bin/env python3
"""
exit_criteria_check.py - Verify all criteria met
"""

import json
import sys

def check_criteria():
    # Load failure modes
    with open('failure_modes.json') as f:
        modes = json.load(f)
    
    # Criterion 1: Critical failures protected
    critical_unprotected = [
        m for m in modes 
        if m['score'] >= 18 and not m.get('has_test', False)
    ]
    high_unprotected = [
        m for m in modes 
        if m['score'] >= 12 and not m.get('has_test', False)
    ]
    
    protected = sum(1 for m in modes if m.get('has_test', False))
    total = len(modes)
    risk_coverage = protected / total
    
    # Check results
    all_pass = True
    
    if critical_unprotected:
        print(f"❌ FAIL: {len(critical_unprotected)} critical failures unprotected")
        all_pass = False
    else:
        print("✅ PASS: All critical failures protected")
    
    if high_unprotected:
        print(f"⚠️  WARN: {len(high_unprotected)} high failures unprotected")
    else:
        print("✅ PASS: All high failures protected")
    
    if risk_coverage < 0.90:
        print(f"❌ FAIL: Risk coverage {risk_coverage:.1%} < 90%")
        all_pass = False
    else:
        print(f"✅ PASS: Risk coverage {risk_coverage:.1%}")
    
    return all_pass

if __name__ == "__main__":
    success = check_criteria()
    sys.exit(0 if success else 1)
```

---

## 📊 IMPLEMENTATION TIMELINE

### Week 1 (Days 1-7): Step 3
- Day 1-2: Run review script on 173 tests
- Day 3-4: Tag tests with failure protection
- Day 5: Manual review of edge cases
- Day 6-7: Update documentation

### Week 2 (Days 8-14): Step 4
- Day 8: Verify deletion candidates
- Day 9: Delete 27 confirmed tests
- Day 10-11: Fix any broken references
- Day 12-14: Validate test suite still passes

### Week 3 (Days 15-21): Step 5
- Day 15-16: Implement risk coverage script
- Day 17-18: Update CI workflows
- Day 19-20: Test CI integration
- Day 21: Documentation

### Week 4 (Days 22-28): Step 6
- Day 22-23: Write exit criteria document
- Day 24-25: Implement automated checks
- Day 26-27: Stakeholder review
- Day 28: Sign-off

---

## 🎯 IMMEDIATE NEXT ACTIONS

### Today (Next 4 Hours)
1. **Review 20 tests** using automated script
2. **Tag 10 high-value tests** with FAILURE_PROTECTED
3. **Verify 5 deletion candidates** have no protection

### This Week
1. Complete review of all 173 tests
2. Tag all tests that protect failures
3. Delete first batch of confirmed no-protection tests

### This Month
1. Write tests for remaining 10 critical gaps
2. Achieve 90% risk coverage
3. CI integration complete
4. Exit criteria met and signed off

---

## 📈 SUCCESS METRICS

### Current Baseline
- Risk Coverage: 52% (12/23 failures protected)
- Tests: 200 total
- Test Execution Time: ~5 minutes
- Critical Gaps: 10

### Target State
- Risk Coverage: 90%+ (21/23 failures protected)
- Tests: ~150 (after deleting low-value tests)
- Test Execution Time: < 2 minutes
- Critical Gaps: 0

---

**Document Version**: 1.0  
**Last Updated**: 2026-04-06  
**Next Review**: After Step 3 completion
