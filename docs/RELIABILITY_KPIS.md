# Reliability KPIs and SLOs - BharatMarket AI

Service Level Objectives and Key Performance Indicators for production reliability.

## Service Level Objectives (SLOs)

### System Availability

| Metric | Target | Measurement Window | Alert Threshold |
|--------|--------|-------------------|-----------------|
| Uptime | 99.9% | 30 days | < 99.5% |
| Error Rate | < 1% | 5 minutes | > 2% |
| Successful Requests | > 99% | 1 hour | < 98% |

### Performance

| Metric | Target | Measurement Window | Alert Threshold |
|--------|--------|-------------------|-----------------|
| P50 Latency | < 50ms | 1 hour | > 100ms |
| P95 Latency | < 100ms | 1 hour | > 200ms |
| P99 Latency | < 200ms | 1 hour | > 500ms |
| Throughput | > 500 RPS | 1 minute | < 300 RPS |

### Cache Performance

| Metric | Target | Measurement Window | Alert Threshold |
|--------|--------|-------------------|-----------------|
| Hit Rate | > 70% | 1 hour | < 50% |
| Miss Rate | < 30% | 1 hour | > 50% |
| Eviction Rate | < 10/min | 1 hour | > 50/min |

### Circuit Breaker Health

| Metric | Target | Measurement Window | Alert Threshold |
|--------|--------|-------------------|-----------------|
| State | CLOSED | Real-time | OPEN > 5 min |
| Rejection Rate | < 1% | 5 minutes | > 5% |
| Transition Frequency | < 5/hour | 1 hour | > 10/hour |

## Key Performance Indicators (KPIs)

### Reliability Metrics

#### MTTR - Mean Time To Recovery
**Definition:** Average time from incident detection to resolution

| Target | Current | Trend |
|--------|---------|-------|
| < 30 minutes | TBD | Track |

**Measurement:**
- Record incident start time (alert fired)
- Record incident end time (alert cleared)
- Calculate average over last 30 days

**Improvement Actions:**
- Improve alerting speed
- Better runbook documentation
- Automated mitigation scripts

#### MTTD - Mean Time To Detect
**Definition:** Average time from issue start to alert firing

| Target | Current | Trend |
|--------|---------|-------|
| < 5 minutes | TBD | Track |

**Measurement:**
- Compare issue start time (from logs) to alert time
- Calculate average over last 30 days

**Improvement Actions:**
- Tighter monitoring intervals
- More sensitive thresholds
- Proactive anomaly detection

#### MTBF - Mean Time Between Failures
**Definition:** Average time between production incidents

| Target | Current | Trend |
|--------|---------|-------|
| > 7 days | TBD | Track |

**Measurement:**
- Count incidents in last 30 days
- Average days between incidents

**Improvement Actions:**
- Better testing (catch before production)
- Chaos engineering (find weaknesses)
- Architecture improvements

### Quality Metrics

#### Test Catch Rate
**Definition:** % of production incidents caught by existing tests

| Target | Current | Trend |
|--------|---------|-------|
| > 70% | 0% (no incidents yet) | Track |

**Measurement:**
- For each incident: Was it caught by tests? (YES/NO)
- Calculate % over time

**Improvement Actions:**
- Add regression tests for uncaught incidents
- Improve test coverage in high-risk areas
- Better chaos testing

#### Zero-Repeat Failure Rate
**Definition:** % of incident types that never recur after fix

| Target | Current | Trend |
|--------|---------|-------|
| 100% | TBD | Track |

**Measurement:**
- Track incident categories
- Count recurrences of same root cause

**Improvement Actions:**
- Comprehensive regression tests
- Root cause analysis discipline
- Incident post-mortems

### Delivery Metrics

#### Deployment Success Rate
**Definition:** % of deployments that complete without rollback

| Target | Current | Trend |
|--------|---------|-------|
| > 95% | TBD | Track |

**Measurement:**
- Count deployments in last 30 days
- Count rollbacks
- Calculate success %

**Improvement Actions:**
- Better pre-deployment testing
- Improved canary process
- Feature flags for risky changes

#### Lead Time for Changes
**Definition:** Time from commit to production deployment

| Target | Current | Trend |
|--------|---------|-------|
| < 1 hour | TBD | Track |

**Measurement:**
- Commit timestamp to deploy complete
- Average over last 30 days

**Improvement Actions:**
- CI/CD optimization
- Parallel testing
- Automated deployment gates

#### Change Failure Rate
**Definition:** % of deployments that cause incidents

| Target | Current | Trend |
|--------|---------|-------|
| < 10% | TBD | Track |

**Measurement:**
- Count deployments
- Count deployment-related incidents
- Calculate failure %

**Improvement Actions:**
- Better testing
- Canary deployments
- Automated rollback

### Operational Metrics

#### Alert Quality
**Definition:** Ratio of actionable alerts to total alerts

| Target | Current | Trend |
|--------|---------|-------|
| > 80% | TBD | Track |

**Measurement:**
- Count total alerts
- Count alerts that led to action
- Calculate actionable %

**Improvement Actions:**
- Tune thresholds
- Remove noisy alerts
- Better alert grouping

#### On-Call Response Time
**Definition:** Time from alert to human acknowledgment

| Target | Current | Trend |
|--------|---------|-------|
| P0: 5 min | TBD | Track |
| P1: 15 min | TBD | Track |

**Measurement:**
- Alert timestamp to acknowledgement timestamp
- By severity level

**Improvement Actions:**
- Better paging system
- Clear escalation paths
- On-call training

## Error Budget

### Definition
**Error Budget:** Allowable downtime / failures before halting feature work

**Calculation:**
- SLO: 99.9% uptime = 0.1% error budget
- Monthly: 0.1% of 30 days = 43 minutes
- Quarterly: 0.1% of 90 days = 2.16 hours

### Error Budget Policy

**When error budget is healthy (> 50% remaining):**
- ✅ Normal feature development
- ✅ Regular deployments
- ✅ Experimentation encouraged

**When error budget is at risk (< 50% remaining):**
- ⚠️ Reduced deployment frequency
- ⚠️ Mandatory canary deployments
- ⚠️ Enhanced monitoring

**When error budget is exhausted (< 10% remaining):**
- 🛑 Halt non-critical deployments
- 🛑 Focus on reliability work only
- 🛑 Incident post-mortems required

### Error Budget Tracking

```bash
# Check current error budget
python -c "
from monitoring.metrics import metrics
from datetime import datetime, timedelta

# Get error rate for last 30 days
snapshot = metrics.snapshot()
error_rate = snapshot.system['error_rate']

# Calculate budget burn
budget_remaining = max(0, 0.001 - error_rate)  # 0.1% = 0.001
print(f'Error rate: {error_rate:.3%}')
print(f'Budget remaining: {budget_remaining:.3%}')
print(f'Status: {\"HEALTHY\" if budget_remaining > 0.0005 else \"AT RISK\" if budget_remaining > 0.0001 else \"EXHAUSTED\"}')
"
```

## Dashboards and Reporting

### Weekly Reliability Report

Auto-generated every Monday:

```
📊 WEEKLY RELIABILITY REPORT - 2026-04-07

SLO COMPLIANCE:
✅ Uptime: 99.95% (target: 99.9%)
✅ Error Rate: 0.3% (target: <1%)
✅ P95 Latency: 45ms (target: <100ms)

RELIABILITY KPIs:
MTTR: 15 minutes (target: <30 min) ✅
MTTD: 3 minutes (target: <5 min) ✅
Test Catch Rate: 80% (target: >70%) ✅
Deployment Success: 98% (target: >95%) ✅

INCIDENTS:
Total: 2
P0: 0, P1: 1, P2: 1
Caught by Tests: 1/2 (50%)

ERROR BUDGET:
Remaining: 65% (Healthy) ✅

TRENDS:
Error rate: ↓ improving
MTTR: ↓ improving
Test catch rate: ↑ improving
```

### Monthly Executive Summary

High-level metrics for leadership:

- System availability (SLO compliance)
- Reliability trends (month-over-month)
- Incident summary (count, severity, impact)
- Error budget status
- Key improvements made

## Continuous Improvement

### Review Cadence

| Review Type | Frequency | Owner | Focus |
|-------------|-----------|-------|-------|
| Daily Standup | Daily | On-call | Active issues |
| Weekly Review | Weekly | QA Lead | KPI trends |
| Monthly Review | Monthly | Engineering | SLO compliance |
| Quarterly Review | Quarterly | CTO | Strategy |

### Improvement Process

```
1. MEASURE - Collect KPI data
2. ANALYZE - Identify gaps
3. PRIORITIZE - Focus on high-impact
4. IMPLEMENT - Make changes
5. VALIDATE - Measure improvement
6. STANDARDIZE - Document best practices
```

## Success Criteria

**Reliability Engineering Success =**
- ✅ SLOs consistently met
- ✅ MTTR trending down
- ✅ Test catch rate > 70%
- ✅ Zero-repeat failures
- ✅ Error budget healthy
- ✅ Team confidence high

---

**Document:** RELIABILITY_KPIS.md  
**Owner:** SRE Team + QA Lead  
**Review:** Weekly  
**Last Updated:** 2026-04-07
