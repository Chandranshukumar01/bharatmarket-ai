# Performance Issues Runbook - BharatMarket AI

**For**: SREs, DevOps, On-call Engineers  
**Scope**: Load testing failures, performance regressions, production incidents  
**Last Updated**: 2026-03-17 (Week 1 Phase 3)

---

## Quick Reference: Alert Thresholds

| Metric | Warning | Critical | Action |
|--------|---------|----------|--------|
| Campaign gen p95 | 3000-5000ms | >5000ms | Scale or investigate |
| Cache hit rate | 60-80% | <60% | Check cache connectivity |
| Error rate | 1-5% | >5% | Circuit breaker mode |
| LLM calls/batch | 2-5 | >10 | Cache stampede suspected |
| DB pool usage | 70-85% | >90% | Add connection pool |

---

## Issue 1: Cache Stampede Detected

### Symptoms
- Multiple identical requests triggering LLM calls
- LLM cost spike in dashboard
- `test_cache_stampede.py` failing
- Logs showing: "100 requests for key=festival:diwali:jaipur"

### Diagnosis
```bash
# Check singleflight stats
python -c "
from backend.utils.async_singleflight import get_prediction_singleflight
sf = get_prediction_singleflight()
print(sf.get_stats())
"

# Expected (healthy):
# {'coalesced_requests': 995, 'single_executions': 5, 'efficiency': 200.0}

# Problem (broken):
# {'coalesced_requests': 0, 'single_executions': 1000, 'efficiency': 1.0}
```

### Resolution

**Immediate (stop the bleeding)**:
```python
# Emergency: Disable cache temporarily
REDIS_URL = ""  # Force cache bypass
# OR
SEMANTIC_CACHE_ENABLED = False
```

**Short-term (fix singleflight)**:
1. Check `backend/utils/async_singleflight.py` exists
2. Verify import in `prediction_cache.py`:
   ```python
   from backend.utils.async_singleflight import get_prediction_singleflight
   ```
3. Ensure usage in cache miss path:
   ```python
   singleflight = get_prediction_singleflight()
   result = await singleflight.do(cache_key, compute_and_cache)
   ```

**Long-term (prevent recurrence)**:
- Add `test_cache_stampede.py` to CI pipeline
- Set alert: `efficiency < 50` in singleflight stats

### Prevention
```python
# Monitor singleflight efficiency
efficiency = stats['efficiency']
if efficiency < 50:
    alert("Cache stampede suspected: efficiency={efficiency}")
```

---

## Issue 2: High Campaign Generation Latency (p95 > 3000ms)

### Symptoms
- Users report slow campaign generation
- Locust tests show p95 > 3000ms
- Dashboard latency spikes

### Diagnosis Steps

**Step 1: Identify bottleneck component**
```bash
# Check which service is slow
locust -f tests/load/locustfile_advanced.py --headless -u 10 -r 2 --run-time 60s

# Analyze breakdown:
# - If health check slow → Server overloaded
# - If templates slow → Redis issue
# - If campaign gen slow → LLM/TimeGPT or DB
```

**Step 2: Check TimeGPT latency**
```python
from backend.services.timegpt_service import get_timegpt_stats
print(get_timegpt_stats())  # Check p95 TimeGPT latency
```

**Step 3: Check DB connection pool**
```sql
-- PostgreSQL
SELECT count(*), state FROM pg_stat_activity GROUP BY state;
-- If active > 80% of max_connections, pool exhausted
```

**Step 4: Check async task accumulation**
```python
import asyncio
print(f"Active tasks: {len(asyncio.all_tasks())}")
# If > 1000, possible task leak
```

### Resolution

**Bottleneck: TimeGPT/LLM latency**
```python
# Solutions:
# 1. Enable aggressive caching (already done with singleflight)
# 2. Add request timeout
# 3. Implement circuit breaker for TimeGPT

TIMEGPT_TIMEOUT = 10  # seconds
TIMEGPT_CIRCUIT_BREAKER_THRESHOLD = 5  # errors
```

**Bottleneck: Database connection pool**
```python
# Increase pool size in settings
DATABASE_POOL_SIZE = 20  # default 10
DATABASE_MAX_OVERFLOW = 30  # default 20
```

**Bottleneck: Async task leak**
```python
# In auto_optimizer.py, ensure task cleanup:
async def stop(self):
    self.running = False
    if self._task:
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None  # Important: clear reference
```

### Prevention
- Set p95 alert at 3000ms
- Weekly load test in CI
- Database pool monitoring

---

## Issue 3: auto_optimizer Deadlock Under Load

### Symptoms
- Campaign optimization stops processing
- CPU usage drops to near 0%
- No new optimization cycles logged
- `auto_optimizer` status shows "running" but no progress

### Diagnosis
```python
# Check optimizer status
from backend.services.auto_optimizer import get_auto_optimizer
opt = get_auto_optimizer()
print(f"Running: {opt.running}")
print(f"Task done: {opt._task.done() if opt._task else 'N/A'}")
print(f"Task exception: {opt._task.exception() if opt._task and opt._task.done() else 'N/A'}")
```

### Root Causes

**Cause 1: Database transaction deadlock**
```python
# _apply_optimizations may hold lock while:
# 1. Reading campaign performance
# 2. Writing optimization changes
# Under load, concurrent campaigns create circular wait
```

**Cause 2: Asyncio lock contention**
```python
# If using asyncio.Lock() in _fetch_performance()
# Multiple campaigns waiting on same lock
```

**Cause 3: TaskGroup exception handling**
```python
# Python 3.12 TaskGroup: if one task fails, all are cancelled
# If exception not caught properly, loop breaks
```

### Resolution

**Immediate: Restart optimizer**
```python
await stop_auto_optimizer()
await asyncio.sleep(1)  # Allow cleanup
await start_auto_optimizer()
```

**Fix: Add timeout to DB operations**
```python
async def _apply_optimizations(self, campaign_id, recommendations):
    async with asyncio.timeout(30):  # 30-second timeout
        async with db_transaction() as txn:
            # ... apply changes
```

**Fix: Use asyncio.Semaphore for concurrency control**
```python
class AutoOptimizer:
    def __init__(self):
        self._db_semaphore = asyncio.Semaphore(5)  # Max 5 concurrent DB ops
    
    async def _fetch_performance(self, campaign_id):
        async with self._db_semaphore:
            return await db.query(...)
```

**Fix: Circuit breaker for failing campaigns**
```python
self._failure_counts = {}

async def analyze_and_optimize(self, campaign_id):
    if self._failure_counts.get(campaign_id, 0) > 3:
        logger.warning(f"Skipping campaign {campaign_id} - too many failures")
        return OptimizationResult(campaign_id=campaign_id, status="skipped")
    
    try:
        # ... optimization logic
    except Exception as e:
        self._failure_counts[campaign_id] = self._failure_counts.get(campaign_id, 0) + 1
        raise
```

---

## Issue 4: Redis Connection Exhaustion

### Symptoms
- Cache operations timing out
- `Redis unavailable` errors in logs
- Connection pool exhausted errors

### Diagnosis
```bash
# Check Redis connection stats
redis-cli INFO clients
# Look for: connected_clients, blocked_clients

# Check for connection leaks
redis-cli CLIENT LIST | wc -l
# Compare to expected connection count
```

### Resolution
```python
# In backend/services/clients.py
@lru_cache(maxsize=1)
def get_redis_client():
    # Ensure connection pool settings
    client = redis.Redis.from_url(
        settings.redis_url,
        max_connections=50,  # Increase from default
        socket_timeout=5,
        socket_connect_timeout=5,
        retry_on_timeout=True,
    )
    return client
```

---

## Issue 5: Supabase RLS Policy Failures Under Load

### Symptoms
- Auth errors spike under load
- `401 Unauthorized` for valid users
- Database connection pool errors

### Diagnosis
```sql
-- Check active connections
SELECT count(*), usename, application_name 
FROM pg_stat_activity 
GROUP BY usename, application_name;

-- Check RLS execution time
EXPLAIN ANALYZE SELECT * FROM campaigns WHERE user_id = 'test-user';
```

### Resolution
```python
# Add connection pool monitoring
async def get_auth_stats():
    return {
        "pool_size": db.pool.size(),
        "checked_in": db.pool.checkedin(),
        "checked_out": db.pool.checkedout(),
    }
```

---

## Load Testing Commands (Quick Reference)

### Baseline Test (10 users, 60 seconds)
```bash
locust -f tests/load/locustfile_advanced.py \
  --headless -u 10 -r 2 --run-time 60s \
  --host http://localhost:8000 \
  --csv=baseline_$(date +%Y%m%d_%H%M%S)
```

### Stampede Test (100 concurrent, identical requests)
```bash
locust -f tests/load/locustfile_advanced.py \
  CampaignLoadUser \
  --headless -u 100 -r 50 --run-time 60s \
  --host http://localhost:8000
```

### Campaign Stress Test (50 users, 5 minutes)
```bash
locust -f tests/load/locustfile_advanced.py \
  --headless -u 50 -r 10 --run-time 300s \
  --host http://localhost:8000 \
  --csv=campaign_stress_$(date +%Y%m%d)
```

### Auth Load Test
```bash
locust -f tests/load/locustfile_advanced.py \
  AuthLoadUser \
  --headless -u 50 -r 20 --run-time 120s \
  --host http://localhost:8000
```

---

## Performance Checklist (Pre-Launch)

- [ ] p95 campaign generation < 3000ms (50 concurrent users)
- [ ] Cache hit rate > 80% (after warmup)
- [ ] No cache stampede (100 concurrent identical requests = 1 backend call)
- [ ] Auth p95 < 500ms (50 concurrent users)
- [ ] Error rate < 1% under load
- [ ] auto_optimizer handles 10 concurrent campaigns without deadlock
- [ ] DB connection pool usage < 80% at peak load
- [ ] Redis connection pool usage < 80% at peak load

---

## Emergency Contacts & Escalation

| Severity | Response Time | Action |
|----------|---------------|--------|
| P0 (site down) | 15 min | All hands, stop deployment |
| P1 (major feature broken) | 1 hour | Rollback to last stable |
| P2 (performance degraded) | 4 hours | Scale up, enable circuit breakers |
| P3 (minor impact) | 24 hours | Schedule fix for next sprint |

---

*Runbook version: 2026-03-17*  
*Next review: Post-Week 4 completion*  
*Owner: Platform Engineering*
