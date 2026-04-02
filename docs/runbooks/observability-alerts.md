# Operational Runbooks

## BharatMarket AI - Observability Alert Runbooks

**Last Updated:** April 2026  
**Scope:** Prometheus alerts, Grafana dashboards, p999 anomaly detection, SLO monitoring

---

## Alert Categories

| Category | Alerts |
|----------|--------|
| **Latency** | HighP99Latency, CriticalP999Latency, P999LatencySpike, P999TailLatencyDegradation, P999VsP99Divergence, EventLoopBlocked, EventLoopLagAnomaly |
| **Errors** | HighErrorRate, CriticalErrorRate, LatencyOutlierBurst |
| **Redis** | RedisHighLatency, RedisConnectionPoolExhausted |
| **Infrastructure** | HighCPUUsage, HighMemoryUsage, PodCrashLooping, HPAAtMaxCapacity |
| **Tracing** | OTelCollectorHighDropRate, JaegerStorageFull |
| **SLO** | SLOErrorBudgetBurnFast, SLOErrorBudgetBurnSlow, SLOLatencyP99Breach, SLOLatencyP999Warning, HealthScoreDegraded |
| **Chaos** | ChaosTestFailed, ChaosSuiteStalled |

---

## 1. HighP99Latency / CriticalP999Latency

**Severity:** Warning (p99) / Critical (p999)

### Symptoms
- API response times degraded
- p99 latency > 100ms or p999 latency > 200ms
- Event loop lag may be elevated

### Diagnosis

1. **Check current latency distribution:**
```bash
# Query Prometheus
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
histogram_quantile(0.999, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
```

2. **Check event loop lag:**
```bash
event_loop_lag_seconds > 0.05
```

3. **Identify slow endpoints:**
```bash
# In Grafana: RED Method Dashboard
# Sort by p99 latency descending
```

4. **Check resource utilization:**
```bash
# CPU/Memory per pod
top pods -n default
```

### Common Causes & Fixes

| Cause | Symptoms | Fix |
|-------|----------|-----|
| Event loop blocking | High `event_loop_lag_seconds` | Check for sync I/O in async context, add `run_in_executor` |
| Redis slow | High `redis_latency_ms` | Check Redis CPU, add replicas, lower timeout to 500ms |
| DB slow | High `db_query_latency_ms` | Add indexes, optimize queries, check connection pool |
| CPU saturation | High CPU usage | Scale pods via HPA, check CPU limits |
| Memory pressure | High memory, GC pauses | Check for memory leaks, optimize object allocation |

### Resolution Steps

1. **Immediate:** Check if it's a transient spike or sustained
2. **Identify:** Use Jaeger traces to find slow spans
3. **Profile:** Check Parca CPU profiles for hotspots
4. **Fix:** Apply appropriate fix from table above
5. **Validate:** Run chaos test to verify fix

### Prevention
- Keep `event_loop_lag_seconds` < 20ms
- Redis timeout: 500ms with circuit breaker
- DB query timeout: 1s with connection pool limits
- HPA at 60% CPU trigger

---

## 2. EventLoopBlocked

**Severity:** Warning

### Symptoms
- Event loop lag > 50ms
- Async operations stalling
- Non-blocking I/O violated

### Diagnosis

1. **Check event loop lag trend:**
```bash
event_loop_lag_seconds
```

2. **Identify blocking code:**
- Check application logs for synchronous operations
- Look for `time.sleep()` in async context
- Check for heavy computation without `run_in_executor`

3. **Use Pixie to see syscall delays:**
```bash
px run px/slow_http_requests
```

### Common Causes

1. **Synchronous I/O in async context:**
```python
# BAD - blocks event loop
data = requests.get(url)  # Use httpx.AsyncClient instead

# GOOD
async with httpx.AsyncClient() as client:
    resp = await client.get(url)
```

2. **CPU-bound work in async:**
```python
# BAD - blocks event loop
result = heavy_computation()

# GOOD - run in thread pool
loop = asyncio.get_event_loop()
result = await loop.run_in_executor(None, heavy_computation)
```

3. **File I/O without executor:**
```python
# BAD
with open('file.txt') as f:
    data = f.read()

# GOOD
loop = asyncio.get_event_loop()
data = await loop.run_in_executor(None, read_file)
```

### Resolution

1. **Find blocking code:**
```bash
# Add logging to detect blocking operations
grep -r "time.sleep\|requests\.\|open(" backend/api/
```

2. **Fix violations:**
- Replace `requests` with `httpx.AsyncClient`
- Move sync I/O to thread pool
- Add `asyncio.Semaphore(100)` for concurrency limits

3. **Verify fix:**
```bash
# Run chaos test
py -3.12 backend/tests/chaos/chaos_suite.py
```

---

## 3. HighErrorRate / CriticalErrorRate

**Severity:** Warning (>1%) / Critical (>5%)

### Symptoms
- HTTP 5xx errors increasing
- Error rate above threshold

### Diagnosis

1. **Check error rate by status code:**
```bash
sum(rate(http_requests_total{status=~"5.."}[5m])) by (status)
```

2. **Check error rate by endpoint:**
```bash
sum(rate(http_requests_total{status=~"5.."}[5m])) by (handler)
```

3. **Check application logs:**
```bash
kubectl logs -l app=bharatmarket-ai-api -n default --tail=100 | grep ERROR
```

4. **Check traces in Jaeger:**
- Filter by error status
- Look for failed spans

### Common Causes

| Status | Cause | Fix |
|--------|-------|-----|
| 500 | Application crash | Check logs, fix code |
| 502 | Pod not ready | Check pod status, readiness probe |
| 503 | Service unavailable | Check dependencies (Redis, DB) |
| 504 | Gateway timeout | Check upstream latency, increase timeout |
| 429 | Rate limiting | Check rate limit config, increase if needed |

### Resolution

1. **Identify error type** from status codes
2. **Check application logs** for stack traces
3. **Check dependencies** (Redis, PostgreSQL, Neo4j)
4. **Fix root cause**
5. **Monitor error rate** until < 0.1%

---

## 4. RedisHighLatency / RedisConnectionPoolExhausted

**Severity:** Warning (latency) / Critical (pool)

### Symptoms
- Redis operations slow
- Connection pool at capacity
- Cache timeouts

### Diagnosis

1. **Check Redis latency:**
```bash
redis_latency_ms_bucket
histogram_quantile(0.99, sum(rate(redis_latency_ms_bucket[5m])) by (le))
```

2. **Check connection pool:**
```bash
connection_pool_usage
connection_pool_active
connection_pool_max
```

3. **Check Redis server health:**
```bash
# If using Redis exporter
redis_connected_clients
redis_used_memory
redis_cpu_usage
```

### Common Causes

1. **Redis CPU saturation:**
   - Too many operations per second
   - Expensive operations (KEYS, large hashes)

2. **Network latency:**
   - Redis and app in different AZs
   - Network congestion

3. **Connection pool too small:**
   - Default pool insufficient for load
   - Connection leaks

### Resolution

1. **Increase pool size:**
```python
# redis_client.py
redis.Redis.from_url(
    url,
    max_connections=1000,  # Increase from default
    socket_keepalive=True,
    health_check_interval=30,
)
```

2. **Add Redis replicas:**
   - Use read replicas for GET operations
   - Keep master for writes

3. **Optimize operations:**
   - Avoid `KEYS *` - use `SCAN`
   - Pipeline multiple operations
   - Use connection pooling

4. **Add circuit breaker:**
```python
# Fail fast if Redis is slow
if redis_latency_ms > 500:
    return fallback_cache_or_db()
```

---

## 5. HPAAtMaxCapacity

**Severity:** Warning

### Symptoms
- HPA scaled to max replicas
- Load increasing but no more capacity
- Latency increasing

### Diagnosis

1. **Check HPA status:**
```bash
kubectl get hpa -n default
kubectl describe hpa bharatmarket-ai-api -n default
```

2. **Check resource utilization:**
```bash
kubectl top pods -n default
```

3. **Check incoming request rate:**
```bash
rate(http_requests_total[1m])
```

### Resolution

1. **Immediate - Increase max replicas:**
```yaml
# k8s/deployment.yaml
spec:
  maxReplicas: 20  # Increase from current
```

2. **Medium-term - Add nodes:**
```bash
# If cluster autoscaler is enabled, it should add nodes
# Otherwise manually add nodes to the cluster
```

3. **Long-term - Optimize:**
   - Profile code to reduce CPU usage
   - Add caching to reduce load
   - Optimize database queries

---

## 6. PodCrashLooping

**Severity:** Critical

### Symptoms
- Pod continuously restarting
- Service degradation
- Error rate high

### Diagnosis

1. **Check pod status:**
```bash
kubectl get pods -n default
kubectl describe pod <pod-name> -n default
```

2. **Check logs:**
```bash
kubectl logs <pod-name> -n default --previous
```

3. **Check events:**
```bash
kubectl get events -n default --sort-by=.lastTimestamp | grep <pod-name>
```

### Common Causes

1. **Application crash:**
   - Unhandled exception
   - Missing dependency
   - Config error

2. **Resource limits:**
   - OOMKilled (out of memory)
   - CPU throttling

3. **Health check failures:**
   - Readiness probe failing
   - Liveness probe failing

### Resolution

1. **OOMKilled:**
   - Increase memory limit
   - Check for memory leak
   - Add memory profiling

2. **Application error:**
   - Fix code
   - Add error handling
   - Add logging

3. **Health checks:**
   - Adjust probe thresholds
   - Check dependency health
   - Add startup delay

---

## 7. OTelCollectorHighDropRate / OTelCollectorQueueFull

**Severity:** Warning

### Symptoms
- Traces not appearing in Jaeger
- Span drop rate increasing
- Queue near capacity

### Diagnosis

1. **Check drop rate:**
```bash
rate(otelcol_processor_dropped_spans[5m])
```

2. **Check queue usage:**
```bash
otelcol_exporter_queue_size / otelcol_exporter_queue_capacity
```

3. **Check collector resources:**
```bash
kubectl top pod -l app=otel-collector -n monitoring
```

### Resolution

1. **Increase collector resources:**
```yaml
resources:
  limits:
    memory: "1Gi"  # Increase from 512Mi
    cpu: "1000m"   # Increase from 500m
```

2. **Reduce sampling rate:**
```yaml
# otel-collector-config.yaml
tail_sampling:
  policies:
    - name: probabilistic
      type: probabilistic
      probabilistic: {sampling_percentage: 5}  # Reduce from 10%
```

3. **Scale collectors:**
   - Deploy multiple collector replicas
   - Use load balancer

---

## Quick Reference: Metrics to Check

### Latency Investigation
```promql
# Event loop lag
event_loop_lag_seconds

# HTTP latency by endpoint
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, handler))

# Redis latency
redis_latency_ms

# DB latency
db_query_latency_ms

# Queue wait time
queue_wait_time_ms
```

### Resource Investigation
```promql
# CPU usage
rate(container_cpu_usage_seconds_total[5m])

# Memory usage
container_memory_usage_bytes

# Connection pool
connection_pool_usage
```

### Error Investigation
```promql
# Error rate
rate(http_requests_total{status=~"5.."}[5m])

# Error by endpoint
sum(rate(http_requests_total{status=~"5.."}[5m])) by (handler)
```

---

## 8. P999 Anomaly Detection Alerts (NEW)

### 8.1 P999LatencySpike

**Severity:** Warning

**Symptoms:**
- p999 latency doubled in 1 minute
- Rare queueing events causing tail latency spikes

**Diagnosis:**
```bash
# Check p999 spike pattern
histogram_quantile(0.999, sum(rate(http_request_duration_seconds_bucket[1m])) by (le))
> 2 * histogram_quantile(0.999, sum(rate(http_request_duration_seconds_bucket[5m] offset 5m)) by (le))
```

**Resolution:**
1. Check event loop lag: `event_loop_lag_seconds`
2. Check connection pool: `connection_pool_usage`
3. Look for rare blocking events in traces
4. Run chaos suite to validate defenses

---

### 8.2 P999TailLatencyDegradation

**Severity:** Warning

**Symptoms:**
- p999/p95 ratio > 5x
- Severe tail latency degradation indicating queueing/contention

**Diagnosis:**
```bash
# Check p999/p95 ratio
histogram_quantile(0.999, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
/ histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) > 5
```

**Common Causes:**
- Connection pool exhaustion
- Event loop saturation
- Resource contention

**Resolution:**
1. Scale pods horizontally
2. Check and tune connection pools
3. Verify circuit breakers are active
4. Review HPA scaling behavior

---

### 8.3 SLOErrorBudgetBurnFast

**Severity:** Critical

**Symptoms:**
- >1% errors in 1 hour
- 10% of monthly error budget burned in 1 hour

**Diagnosis:**
```bash
# Check burn rate
sum(rate(http_requests_total{status=~"5.."}[1h])) / sum(rate(http_requests_total[1h])) > 0.01
```

**Resolution:**
1. PAGE ON-CALL IMMEDIATELY
2. Identify error source from traces
3. Apply emergency rollback if deployment-related
4. Engage war room for SEV-1 response

---

## Emergency Contacts

- **Platform Team:** #team-platform on Slack
- **On-Call:** oncall-platform@bharatmarket-ai.local
- **Escalation:** #incidents on Slack (for critical alerts)

---

## Related Documentation

- **Architecture:** `docs/ARCHITECTURE.md`
- **Observability Stack:** `k8s/monitoring/PHASE1-4_SUMMARY.md`
- **Chaos Tests:** `backend/tests/chaos/chaos_suite.py`
- **Production Readiness:** `docs/production-readiness-checklist.md`
- **On-Call Template:** `docs/on-call-runbook-template.md`
- **SLO Dashboard:** `k8s/monitoring/grafana-dashboard-slo.yaml`
