# CI/CD Integration Guide

Integrate QA and reliability checks into developer workflows.

## Overview

QA is not an afterthought—it is part of the development pipeline.

## Pipeline Stages

```
PR Created
    ↓
┌─────────────────────────────────────┐
│ Stage 1: Fast Feedback (2 min)      │
│ - Unit tests (frozen suite)         │
│ - Linting                           │
│ - Type checking                       │
└─────────────────────────────────────┘
    ↓ (Pass?)
┌─────────────────────────────────────┐
│ Stage 2: Integration (3 min)        │
│ - Integration tests                 │
│ - API contract tests                  │
└─────────────────────────────────────┘
    ↓ (Pass?)
┌─────────────────────────────────────┐
│ Stage 3: Quality Gates (5 min)      │
│ - Chaos tests                         │
│ - Performance smoke tests             │
│ - Mutation testing (fast)               │
└─────────────────────────────────────┘
    ↓ (Pass?)
Merge to Main
    ↓
┌─────────────────────────────────────┐
│ Stage 4: Pre-Production (10 min)    │
│ - Full mutation testing               │
│ - Full performance suite              │
│ - Security scanning                     │
└─────────────────────────────────────┘
    ↓ (Pass?)
Deploy to Production
    ↓
┌─────────────────────────────────────┐
│ Stage 5: Production (Continuous)  │
│ - Observability metrics                 │
│ - Alerting                              │
│ - Incident tracking                     │
└─────────────────────────────────────┘
```

## GitHub Actions Workflow

```yaml
# .github/workflows/quality-gates.yml
name: Quality Gates

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

jobs:
  # Stage 1: Fast Feedback (2 min)
  fast-feedback:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Run Unit Tests (Frozen Suite)
        run: |
          python -m pytest tests/unit \
            --tb=short \
            -q \
            --timeout=60
      
      - name: Check Test Count (Should be 118)
        run: |
          TEST_COUNT=$(python -m pytest tests/unit --co -q | tail -1 | grep -oP '\d+(?=test)')
          if [ "$TEST_COUNT" != "118" ]; then
            echo "❌ Test count changed: $TEST_COUNT (expected 118)"
            echo "Freeze policy violation - contact QA Lead"
            exit 1
          fi
          echo "✅ Unit test count: $TEST_COUNT (frozen)"

  # Stage 2: Integration (3 min)
  integration:
    needs: fast-feedback
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Run Integration Tests
        run: |
          export RUN_INTEGRATION_TESTS=1
          python -m pytest tests/integration -v --tb=short

  # Stage 3: Quality Gates (5 min)
  quality-gates:
    needs: integration
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Run Chaos Tests
        run: |
          python -m pytest tests/chaos -v --tb=short
      
      - name: Performance Smoke Test
        run: |
          python -m pytest tests/performance \
            -v \
            -m "not slow" \
            --tb=short
      
      - name: Quick Mutation Check
        run: |
          # Only run on critical modules
          python run_all_mutation_tests.py \
            --modules circuit_breaker \
            --quick-mode

  # Stage 4: Pre-Production (on main only)
  pre-production:
    needs: quality-gates
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Full Mutation Testing
        run: |
          python run_all_mutation_tests.py --all-modules
      
      - name: Full Performance Suite
        run: |
          python -m pytest tests/performance -v --tb=short
```

## Pre-Commit Hooks

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: unit-test-quick
        name: Run unit tests (quick)
        entry: python -m pytest tests/unit -x -q --tb=no
        language: system
        pass_filenames: false
        always_run: true
      
      - id: check-test-count
        name: Verify frozen test count
        entry: scripts/check_test_count.sh
        language: script
        pass_filenames: false
        always_run: true
```

## PR Quality Checklist

Every PR must include:

```markdown
## PR Quality Checklist

- [ ] Unit tests pass (118 tests)
- [ ] No new unit tests added (freeze policy)
- [ ] Integration tests pass (if applicable)
- [ ] No performance regressions
- [ ] Metrics documented (if new features)

### If adding new feature:
- [ ] Integration tests added
- [ ] Feature flags used
- [ ] Observability metrics added

### If fixing bug:
- [ ] Regression test added (if not caught by existing tests)
- [ ] Incident ID linked (if production bug)
```

## Automated Checks Script

```bash
#!/bin/bash
# scripts/ci-quality-checks.sh

echo "🔍 Running CI Quality Checks..."

# 1. Unit tests (frozen)
echo "Running frozen unit test suite..."
python -m pytest tests/unit --tb=short -q
if [ $? -ne 0 ]; then
    echo "❌ Unit tests failed"
    exit 1
fi

# 2. Test count verification
TEST_COUNT=$(python -m pytest tests/unit --co -q | tail -1 | grep -oP '\d+(?=test)')
if [ "$TEST_COUNT" != "118" ]; then
    echo "❌ Test count violation: $TEST_COUNT (expected 118)"
    exit 1
fi
echo "✅ Test count: $TEST_COUNT (frozen)"

# 3. Integration tests
if [ "$RUN_INTEGRATION_TESTS" = "1" ]; then
    echo "Running integration tests..."
    python -m pytest tests/integration --tb=short -q
fi

# 4. Observability tests
echo "Running observability tests..."
python -m pytest tests/unit/test_observability.py --tb=short -q

# 5. Generate metrics report
echo "Generating quality metrics..."
python -c "
from monitoring.metrics import metrics
snapshot = metrics.snapshot()
print(f\"Error rate: {snapshot.system['error_rate']:.2%}\")
print(f\"Cache hit rate: {snapshot.cache['hit_rate']:.2%}\")
"

echo "✅ All quality checks passed"
```

## Dashboard Integration

### GitHub PR Status

Configure branch protection:
```
Branch: main
Protection:
  - Require status checks:
    - fast-feedback
    - integration
    - quality-gates
  - Require reviews: 1
  - Require up-to-date branches: true
```

### Slack Notifications

```python
# scripts/slack_notify.py
import os
import requests

def notify_deployment(metrics_snapshot):
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    
    payload = {
        "text": f"🚀 Deployment to Production\n"
                f"Error rate: {metrics_snapshot.system['error_rate']:.2%}\n"
                f"Latency p95: {metrics_snapshot.system['latency_percentiles']['p95']:.1f}ms\n"
                f"Cache hit rate: {metrics_snapshot.cache['hit_rate']:.1%}"
    }
    
    requests.post(webhook_url, json=payload)
```

## Developer Workflow

### Daily Workflow

```
1. Write code
2. Run locally: pytest tests/unit -x (fast feedback)
3. Commit (pre-commit hooks run)
4. Push → CI runs (2 min)
5. PR created → full suite runs (10 min)
6. Merge → deploy to production
7. Monitor metrics in production
```

### Weekly Workflow

```
Monday: Weekly reliability review
Daily: Monitor production metrics
On Incident: Record in reliability system
On Call: Respond to alerts within SLA
```

## Metrics in CI/CD

Track these metrics over time:

| Metric | Target | CI/CD Stage |
|--------|--------|-------------|
| Unit test duration | <2 min | Fast feedback |
| Integration test duration | <3 min | Integration |
| Total pipeline | <10 min | Quality gates |
| Flaky test rate | 0% | All stages |
| Test count | 118 (frozen) | Fast feedback |

## Incident Response in CI/CD

When build fails:

```
1. Check if legitimate failure or flaky test
2. If flaky: Delete or fix test (per deletion policy)
3. If legitimate: Fix code, verify with test
4. If new failure pattern: Consider regression test
5. Update incident log if production-related
```

## Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Pipeline success rate | >95% | CI/CD logs |
| Time to merge | <30 min | GitHub PRs |
| Test feedback time | <2 min | CI/CD logs |
| Incident-to-test time | <48 hours | Incident log |
| Developer satisfaction | >4/5 | Quarterly survey |

---

**Document:** CICD_INTEGRATION.md  
**Owner:** DevOps + QA Lead  
**Frequency:** Continuous (CI/CD)  
**Last Updated:** 2026-04-07
