# Deployment Runbook - BharatMarket AI

Standard operating procedure for production deployments.

## Overview

This runbook ensures safe, consistent, and reliable deployments.

## Pre-Deployment Checklist

### 1. Code Quality (30 min before deploy)

- [ ] All unit tests pass (118 tests)
- [ ] Integration tests pass (5 tests)
- [ ] Chaos tests pass (6 tests)
- [ ] Performance baseline met (6 tests)
- [ ] Observability tests pass (9 tests)

**Command:**
```bash
python -m pytest tests/ -v --tb=short
```

### 2. CI/CD Pipeline Health

- [ ] Last 5 builds were successful
- [ ] Average build duration < 10 minutes
- [ ] No flaky tests in last 24 hours
- [ ] No critical alerts in staging

**Command:**
```bash
python scripts/ci_health_check.py --report
```

### 3. Production Health Baseline

- [ ] Current error rate < 1%
- [ ] P95 latency < 100ms
- [ ] Cache hit rate > 50%
- [ ] Circuit breaker stable (CLOSED)

**Command:**
```bash
python -c "from monitoring.metrics import metrics; print(metrics.snapshot())"
```

### 4. Incident Review

- [ ] No unresolved P0/P1 incidents
- [ ] No incidents in last 24 hours related to deployment target
- [ ] On-call engineer notified
- [ ] Rollback plan reviewed

## Deployment Steps

### Step 1: Announce Deployment (5 min)

Post in #deployments Slack channel:
```
🚀 DEPLOYMENT STARTING
Time: 2026-04-07 14:00 UTC
Version: v2.0.1
Changes: Circuit breaker threshold tuning
Rollback window: 30 minutes
Contact: @qa-lead
```

### Step 2: Staging Verification (10 min)

```bash
# Deploy to staging
./deploy.sh staging v2.0.1

# Run smoke tests
python scripts/smoke_tests.py

# Verify metrics
python -c "from monitoring.metrics import metrics; print(metrics.export_prometheus_format())"
```

**Go/No-Go Decision:**
- [ ] Staging smoke tests: PASS
- [ ] Staging metrics: NORMAL
- [ ] Decision: GO / NO-GO

### Step 3: Canary Deployment (15 min)

Deploy to 10% of production traffic:

```bash
# Deploy canary
./deploy.sh production-canary v2.0.1

# Monitor for 15 minutes
python scripts/production_monitor.py &
```

**Watch for:**
- Error rate spike
- Latency increase
- Circuit breaker transitions
- Cache hit rate drop

**Canary Metrics (acceptable thresholds):**
- Error rate < 2% (vs baseline < 1%)
- P95 latency < 150ms (vs baseline < 100ms)
- Circuit breaker: No transitions to OPEN
- No new alerts

**Decision after 15 min:**
- [ ] All metrics within thresholds: PROCEED TO FULL DEPLOY
- [ ] Any metric outside thresholds: ROLLBACK CANARY

### Step 4: Full Production Deploy (10 min)

```bash
# Deploy to 100%
./deploy.sh production v2.0.1

# Run smoke tests immediately
python scripts/smoke_tests.py
```

### Step 5: Post-Deployment Validation (20 min)

**Immediate (0-5 min):**
```bash
# Run smoke tests
python scripts/smoke_tests.py

# Check metrics snapshot
python -c "from monitoring.metrics import metrics; s = metrics.snapshot(); print(f'Error rate: {s.system[\"error_rate\"]:.2%}')"
```

**Short-term (5-20 min):**
```bash
# Keep monitor running
python scripts/production_monitor.py

# Watch dashboard (manual)
# https://grafana.bharatmarket.ai/dashboard
```

**Success Criteria:**
- [ ] Smoke tests: PASS
- [ ] Error rate: < 1%
- [ ] P95 latency: < 100ms
- [ ] No critical alerts
- [ ] Circuit breaker: CLOSED

### Step 6: Deployment Complete (5 min)

Post in #deployments:
```
✅ DEPLOYMENT COMPLETE
Time: 2026-04-07 14:30 UTC
Version: v2.0.1
Status: SUCCESS
Metrics: Error 0.5%, Latency 45ms, Cache 78%
Smoke Tests: 5/5 passed
Monitor for 2 hours, then close
```

## Rollback Procedures

### When to Rollback

**Immediate rollback (within 5 min):**
- Smoke tests fail
- Error rate > 5%
- P95 latency > 500ms
- Circuit breaker stuck OPEN
- Any P0 alert

**Standard rollback (within 30 min):**
- Error rate > 2% sustained
- P95 latency > 200ms sustained
- Cache hit rate < 30%
- 2+ P1 alerts

### Rollback Steps (5 min)

```bash
# 1. Announce rollback
# Post in #deployments: "🚨 ROLLBACK INITIATED - Reason: [error rate spike]"

# 2. Execute rollback
./deploy.sh production rollback

# 3. Verify rollback
python scripts/smoke_tests.py

# 4. Confirm stability (10 min)
python scripts/production_monitor.py

# 5. Post outcome
# "✅ ROLLBACK COMPLETE - System stable, investigating root cause"
```

## Post-Deployment Monitoring

### First 2 Hours

- [ ] Monitor production_monitor.py output
- [ ] Watch Grafana dashboards
- [ ] Respond to any alerts within SLA
- [ ] Document any anomalies

### First 24 Hours

- [ ] Review incident log for new issues
- [ ] Check catch rate metrics
- [ ] Validate no regression in test suite
- [ ] Prepare post-mortem if rollback occurred

## Emergency Contacts

| Role | Contact | SLA |
|------|---------|-----|
| QA Lead | @qa-lead | 5 min |
| SRE Lead | @sre-lead | 5 min |
| Engineering Manager | @eng-mgr | 15 min |
| CTO | @cto | 30 min |

## Tools & Commands Reference

```bash
# Quick status check
python scripts/smoke_tests.py
python -c "from monitoring.metrics import metrics; print(metrics.snapshot())"

# Start monitoring
python scripts/production_monitor.py

# CI health check
python scripts/ci_health_check.py --report

# Reliability report
python -m monitoring.reliability_cli report

# Record incident (if needed)
python -m monitoring.reliability_cli record-incident \
    --severity P2 \
    --component circuit_breaker \
    --root-cause "deployment issue" \
    --symptoms "error rate spike" \
    --test-caught false
```

## Success Metrics

Track these per deployment:

| Metric | Target | Current |
|--------|--------|---------|
| Deployment success rate | >95% | Track |
| Time to deploy | <30 min | Track |
| Rollback rate | <5% | Track |
| Post-deploy incidents | 0 | Track |
| Mean time to detect issues | <5 min | Track |

---

**Document:** DEPLOYMENT_RUNBOOK.md  
**Owner:** SRE Team  
**Frequency:** Per deployment  
**Last Updated:** 2026-04-07
