# Alert Response Guide - BharatMarket AI

Procedures for responding to production alerts.

## Alert Severity Levels

### P0 - Critical (Page Immediately)
- Error rate > 10%
- Complete service outage
- Data loss or corruption
- Security breach

**Response Time:** 5 minutes  
**Escalation:** Immediate to SRE Lead + Engineering Manager

### P1 - High (Page During Business Hours)
- Error rate > 5%
- P95 latency > 500ms
- Circuit breaker stuck OPEN
- Cache completely unavailable

**Response Time:** 15 minutes  
**Escalation:** SRE Lead after 30 min

### P2 - Medium (Slack Notification)
- Error rate > 2%
- P95 latency > 200ms
- Cache hit rate < 50%
- Elevated circuit breaker transitions

**Response Time:** 1 hour  
**Escalation:** Weekly review

### P3 - Low (Log Only)
- Minor metric deviations
- Warning thresholds
- Non-urgent observations

**Response Time:** Next business day  
**Escalation:** Monthly review

## Alert Response Procedures

### General Response Flow

```
1. ACKNOWLEDGE (within SLA)
   ↓
2. ASSESS SEVERITY (is this P0/P1/P2/P3?)
   ↓
3. INVESTIGATE ROOT CAUSE
   ↓
4. MITIGATE (stop the bleeding)
   ↓
5. RESOLVE (fix the issue)
   ↓
6. DOCUMENT (incident log)
   ↓
7. PREVENT (add test if not caught)
```

## Specific Alert Responses

### 🔴 Alert: Circuit Breaker Stuck Open

**Severity:** P1  
**Symptoms:** All requests rejected, service unavailable

**Immediate Response (5 min):**
```bash
# Check circuit state
python -c "
from apps.backend.infrastructure.circuit_breaker import RedisCircuitBreaker
cb = RedisCircuitBreaker.get()
print(f'State: {cb.state}')
print(f'Failure count: {cb.get_stats()[\"failure_count\"]}')
print(f'Last failure: {cb.get_stats()[\"last_failure_time\"]}')
"

# Check external service health
# If Redis down → coordinate with infrastructure team
# If external API down → check vendor status page
```

**Mitigation Options:**
1. **Manual circuit reset** (emergency only):
   ```bash
   # WARNING: Only if root cause is resolved
   python -c "
   from apps.backend.infrastructure.circuit_breaker import RedisCircuitBreaker
   RedisCircuitBreaker.reset()
   "
   ```

2. **Deploy hotfix** if code issue:
   ```bash
   ./deploy.sh production hotfix-branch
   ```

3. **Scale resources** if capacity issue:
   ```bash
   # Coordinate with infrastructure team
   ```

**Resolution:**
- [ ] Root cause identified
- [ ] Fix deployed or service restored
- [ ] Circuit transitions to CLOSED
- [ ] Metrics return to baseline
- [ ] Incident recorded via CLI

### 🔴 Alert: High Error Rate

**Severity:** P1 (if >5%), P2 (if >2%)  
**Symptoms:** Multiple request failures

**Immediate Response (5 min):**
```bash
# Get error breakdown
python -c "
from monitoring.metrics import metrics
snapshot = metrics.snapshot()
print(f\"Error rate: {snapshot.system['error_rate']:.2%}\")
print(f\"Total errors: {snapshot.system['error_count']}\")
print(f\"Total requests: {snapshot.system['request_count']}\")
"

# Check recent deployments
git log --oneline --since="24 hours ago"

# Review error logs
# Check application logs for stack traces
```

**Common Causes & Solutions:**

| Cause | Symptom | Solution |
|-------|---------|----------|
| Recent deployment | Errors started after deploy | Rollback |
| External service down | Specific API errors | Failover / circuit breaker |
| Database issue | DB connection errors | Check DB health |
| Capacity issue | Timeout errors | Scale resources |
| Code bug | Specific exception pattern | Deploy hotfix |

**Mitigation:**
1. **If recent deployment:** Rollback immediately
2. **If external service:** Enable circuit breaker fallback
3. **If capacity:** Scale horizontally
4. **If code bug:** Deploy hotfix or feature flag off

### 🟡 Alert: High Latency (P95 > 200ms)

**Severity:** P2  
**Symptoms:** Slow response times

**Investigation (15 min):**
```bash
# Check latency percentiles
python -c "
from monitoring.metrics import metrics
snapshot = metrics.snapshot()
p = snapshot.system['latency_percentiles']
print(f\"P50: {p['p50']:.1f}ms\")
print(f\"P95: {p['p95']:.1f}ms\")
print(f\"P99: {p['p99']:.1f}ms\")
"

# Check cache performance
print(f\"Cache hit rate: {snapshot.cache['hit_rate']:.1%}\")

# Identify slow operations
# Review application logs for slow queries/endpoints
```

**Common Causes:**
- Cache miss rate increase
- Slow database queries
- External API latency
- Resource contention

**Solutions:**
1. **Cache warming** if cold cache
2. **Query optimization** if DB issue
3. **Circuit breaker timeout tuning** if external API
4. **Resource scaling** if CPU/memory bound

### 🟡 Alert: Low Cache Hit Rate (< 50%)

**Severity:** P2  
**Symptoms:** Cache inefficiency, increased latency

**Investigation:**
```bash
# Check cache metrics
python -c "
from monitoring.metrics import metrics
snapshot = metrics.snapshot()
c = snapshot.cache
print(f\"Hit rate: {c['hit_rate']:.1%}\")
print(f\"Hits: {c['hits']}\")
print(f\"Misses: {c['misses']}\")
print(f\"Evictions: {c['evictions']}\")
"
```

**Common Causes:**
- Cache too small (evictions high)
- Cache keys not matching
- Traffic pattern change
- Cold start after restart

**Solutions:**
1. **Increase cache size** if evictions high
2. **Review cache key logic** if keys not matching
3. **Warm cache** after restart
4. **Tune similarity threshold** if semantic cache

## Incident Documentation

After resolving any P1/P2 alert:

```bash
# Record incident
python -m monitoring.reliability_cli record-incident \
    --severity P1 \
    --component circuit_breaker \
    --root-cause "Redis connection timeout" \
    --symptoms "Circuit stuck OPEN, 100% request rejection" \
    --test-caught false

# Generate report for post-mortem
python -m monitoring.reliability_cli report
```

**Required Documentation:**
1. Timeline of events
2. Root cause analysis
3. Mitigation steps taken
4. Resolution time
5. Prevention measures (test added?)

## Alert Tuning

### When to Adjust Thresholds

**Increase threshold if:**
- Alert fires frequently but no real issue
- False positive rate > 20%
- Baseline metrics have shifted permanently

**Decrease threshold if:**
- Real issues missed
- Users report problems before alerts fire
- Incident post-mortem shows late detection

### Threshold Review Schedule

- **Weekly:** Review alert frequency and accuracy
- **Monthly:** Adjust thresholds based on trends
- **Quarterly:** Full alert strategy review

## Response Time SLAs

| Severity | Acknowledge | Initial Response | Resolution Target |
|----------|-------------|------------------|-------------------|
| P0 | 5 min | 15 min | 1 hour |
| P1 | 15 min | 30 min | 4 hours |
| P2 | 1 hour | 2 hours | 24 hours |
| P3 | 4 hours | 1 day | 1 week |

## Escalation Path

```
On-Call Engineer (5 min)
    ↓ (if not resolved)
SRE Lead (15 min)
    ↓ (if not resolved)
Engineering Manager (30 min)
    ↓ (if critical)
CTO (1 hour)
```

## Tools Quick Reference

```bash
# Check system status
python scripts/smoke_tests.py

# Start monitoring
python scripts/production_monitor.py

# View metrics
python -c "from monitoring.metrics import metrics; print(metrics.snapshot())"

# CI/CD status
python scripts/ci_health_check.py --report

# Reliability report
python -m monitoring.reliability_cli report

# Record incident
python -m monitoring.reliability_cli record-incident [args]
```

---

**Document:** ALERT_RESPONSE_GUIDE.md  
**Owner:** SRE Team  
**On-Call Rotation:** Weekly  
**Last Updated:** 2026-04-07
