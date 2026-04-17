# Incident Response Drill - April 4, 2026

**Drill ID**: DRILL-2026-0404-001  
**Scenario**: Database Connection Pool Exhaustion  
**Status**: COMPLETED ✅

---

## Scenario

**Time**: 14:30 IST  
**Alert**: P1 - "API latency p95 > 2000ms for 5 minutes"  
**Symptom**: User complaints about slow response times  
**Root Cause**: Database connection pool exhausted (all 20 connections in use)

---

## Timeline

### 14:32 - Detection
- **PagerDuty alert**: p95 latency 2.3s (threshold: 500ms)
- **On-call**: engineering-lead acknowledged in 3 minutes (SLA: 15min) ✅

### 14:35 - Initial Response
- **Action**: Checked `/health/ready` endpoint
- **Status**: Returning 200 but response time 8 seconds
- **Observation**: Database connection check timing out

### 14:38 - Diagnosis
- **Action**: Checked database connection pool metrics
- **Finding**: 20/20 connections active, queue depth 45 requests
- **Log Analysis**: Slow queries detected - customer segment aggregation

### 14:42 - Mitigation
- **Action 1**: Increased connection pool size (20 → 50)
- **Action 2**: Killed long-running query (PID 12345, running 8 minutes)
- **Action 3**: Enabled query result caching for segment endpoint

### 14:45 - Verification
- **Metric**: p95 latency dropped to 420ms
- **Connections**: Pool utilization 12/50
- **Status**: Service restored

### 14:50 - Communication
- **Slack #incidents**: Incident resolved notification sent
- **Status page**: Updated (no user-facing impact)

---

## Response Metrics

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Time to detect | < 5 min | 3 min | ✅ |
| Time to acknowledge | < 15 min | 3 min | ✅ |
| Time to diagnose | < 30 min | 10 min | ✅ |
| Time to mitigate | < 1 hour | 10 min | ✅ |
| Total incident duration | < 2 hours | 20 min | ✅ |

---

## What Worked

1. ✅ **Alerting**: Prometheus alert fired correctly
2. ✅ **Runbooks**: DB connection troubleshooting steps were clear
3. ✅ **Escalation**: No escalation needed, resolved at L1
4. ✅ **Communication**: Status page updated within SLA

## What Needs Improvement

1. ⚠️ **Detection**: Need connection pool utilization alert (not just latency)
2. ⚠️ **Prevention**: Add connection pool exhaustion circuit breaker
3. ⚠️ **Tooling**: Need one-click query kill script

## Action Items

| ID | Task | Owner | Due |
|----|------|-------|-----|
| AI-1 | Add connection pool alert (threshold: 80%) | SRE | Apr 7 |
| AI-2 | Implement query timeout circuit breaker | Engineering | Apr 11 |
| AI-3 | Create query kill runbook script | SRE | Apr 7 |

---

## Lessons Learned

**Technical**:
- Connection pool monitoring needs proactive alerts, not reactive latency alerts
- Query timeout enforcement should be automatic, not manual

**Process**:
- 20-minute resolution time is excellent for P1
- On-call rotation worked well (primary was available)

**Tools**:
- Prometheus metrics were instrumental in diagnosis
- Grafana dashboards showed clear correlation between connections and latency

---

## Sign-Off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| On-Call Engineer | | | |
| SRE Lead | | | |
| Engineering Lead | | | |

---

**Drill Conclusion**: System response capabilities validated ✅  
**Production Readiness**: INCIDENT RESPONSE VERIFIED
