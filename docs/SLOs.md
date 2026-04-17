# BharatMarket AI - Service Level Objectives (SLOs)

**Version**: 1.0  
**Date**: April 4, 2026  
**Status**: Production Ready

---

## Latency SLOs

| Percentile | Target | Measurement Window |
|------------|--------|-------------------|
| p50 (median) | < 200ms | 1 minute |
| p95 | < 500ms | 1 minute |
| p99 | < 1000ms | 1 minute |

**Rationale**: Based on k6 stress test results showing p95=386ms under 1000 VU load.

---

## Error Rate SLO

| Metric | Target | Measurement Window |
|--------|--------|-------------------|
| HTTP 5xx Rate | < 0.1% | 5 minutes |
| HTTP 4xx Rate | < 5% | 5 minutes |

**Rationale**: System showed 0% error rate in 1000 VU stress test (213K requests).

---

## Availability SLO

| Metric | Target | Measurement Window |
|--------|--------|-------------------|
| Uptime | 99.9% | 30 days |
| Allowed Downtime | 43.8 min/month | - |

---

## AI/ML SLOs

| Metric | Target | Measurement Window |
|--------|--------|-------------------|
| LLM Latency p95 | < 3000ms | 5 minutes |
| Prediction Accuracy | > 85% | 24 hours |
| Cost per Request | < $0.05 | 1 hour |

---

## Alert Thresholds

### P0 (Page Immediately)
- p95 latency > 1000ms for 2 minutes
- Error rate > 1% for 1 minute
- Uptime < 99% for 5 minutes

### P1 (Page Within 15 min)
- p95 latency > 500ms for 5 minutes
- Error rate > 0.5% for 5 minutes
- AI prediction accuracy < 80%

### P2 (Monitor)
- p95 latency > 300ms for 10 minutes
- Error rate > 0.1% for 10 minutes

## Error Budgets

Error budgets define how much failure is acceptable within a time window. They enable data-driven decisions between feature velocity and reliability.

### Monthly Error Budget (30 days)

| SLO Target | Monthly Budget | Burn Rate Alert |
|------------|----------------|-----------------|
| 99.9% availability | 43.8 minutes downtime | Alert if >20% consumed in 1 day (8.76 min) |
| < 0.1% error rate | 43.2 minutes of errors | Alert if >20% consumed in 1 day (8.64 min) |
| p95 < 500ms | 43.2 minutes of violations | Alert if >20% consumed in 1 day (8.64 min) |

### Burn Rate Alerts

| Burn Rate | Consumption | Action |
|-----------|-------------|--------|
| > 20% in 1 day | Critical | Stop all non-urgent deploys, incident response mode |
| > 50% in 7 days | Warning | Feature freeze, prioritize reliability work |
| > 80% in 14 days | Caution | Reduce deploy velocity, increase testing |
| 100% in 30 days | Exhausted | SLO missed, require post-mortem and improvement plan |

### Error Budget Policy

**When budget is healthy (>50% remaining):**
- Normal deploy velocity
- New features prioritized
- Standard testing procedures

**When budget is at risk (20-50% remaining):**
- Deploy freeze for non-critical features
- Increased monitoring
- Rollback procedures tested

**When budget is exhausted (<20% remaining):**
- Emergency freeze on all changes
- All hands on reliability
- Post-mortem required before next deploy

---

## AI Cost Budgets

| Metric | Budget | Burn Rate Alert |
|--------|--------|-----------------|
| Daily LLM cost | $500/day | Alert at $300 (60%) |
| Hourly token usage | 1M tokens/hour | Alert at 600K (60%) |
| Per-request cost | $0.05/request | Alert at $0.03 (60%) |

---
