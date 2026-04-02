# Performance, Load & Latency Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Performance, Load & Latency Production Readiness Assessment

**Purpose**: This document validates the performance characteristics, load testing results, and latency targets required for production deployment at scale (10k RPS target).

**Scope**:
- Performance testing plan and infrastructure
- Target KPIs (p50/p95/p99/p999 latencies)
- Benchmark results and baselines
- Resource utilization monitoring
- Throttling and failover behaviors
- Load testing tools and scripts

**Operational Use**:
- Performance regression detection
- Capacity planning reference
- Incident response for performance issues
- SLO/SLA definition

---

## 2. Performance Testing Plan

### 2.1 Testing Strategy

| Test Type | Purpose | Frequency | Environment |
|-----------|---------|-----------|-------------|
| **Load Testing** | Validate 10k RPS target | Weekly | Staging |
| **Stress Testing** | Find breaking point | Monthly | Staging |
| **Spike Testing** | Sudden traffic spikes | Quarterly | Staging |
| **Soak Testing** | Memory leaks, stability | Quarterly | Staging |
| **Latency Profiling** | Per-endpoint analysis | Per release | Local |
| **Benchmark Regression** | Prevent degradation | Per PR | CI |

### 2.2 Performance Testing Tools

| Tool | Purpose | Status | Integration |
|------|---------|--------|-------------|
| **Locust** | Python load testing | ✅ | `tests/load/` |
| **pytest-benchmark** | Micro-benchmarks | ✅ | CI |
| **k6** | Modern load testing | ❌ | Not implemented |
| **Artillery** | Scenario-based | ❌ | Not implemented |
| **Apache Bench (ab)** | Simple load | ⚠️ | Manual only |
| **Siege** | HTTP load | ⚠️ | Manual only |

### 2.3 Test Scenarios

| Scenario | Endpoint | Load Pattern | Duration | Success Criteria |
|----------|----------|-------------|----------|-----------------|
| **Health Check** | `/health/ready` | 10k RPS | 5 min | p95 < 50ms |
| **Campaign Generation** | `/api/v1/campaigns/generate` | 100 RPS | 10 min | p95 < 5s |
| **Dashboard Load** | `/api/v1/analytics/metrics/*` | 500 RPS | 5 min | p95 < 200ms |
| **Segmentation** | `/api/v1/segments/customers` | 200 RPS | 5 min | p95 < 100ms |
| **Prediction** | `/api/v1/predictions/festival` | 50 RPS | 5 min | p95 < 2s |
| **Search** | `/api/v1/search/semantic` | 100 RPS | 5 min | p95 < 500ms |
| **Mixed Workload** | Multiple endpoints | Variable | 30 min | Error rate < 0.1% |

---

## 3. Target KPIs

### 3.1 Latency Targets

| Endpoint/Operation | p50 Target | p95 Target | p99 Target | p999 Target |
|-------------------|-----------|-----------|-----------|------------|
| **Health Check** | 10ms | 50ms | 100ms | 200ms |
| **Campaign Generate** | 2s | 5s | 10s | 15s |
| **Segmentation** | 50ms | 100ms | 200ms | 500ms |
| **Analytics Query** | 100ms | 200ms | 500ms | 1s |
| **Prediction** | 1s | 2s | 5s | 10s |
| **Search** | 200ms | 500ms | 1s | 2s |
| **PDF Export** | 2s | 5s | 10s | 15s |
| **Webhooks** | 100ms | 200ms | 500ms | 1s |

### 3.2 Throughput Targets

| Metric | Current Claim | Target | Verified |
|--------|---------------|--------|----------|
| **Single Pod RPS** | ~950 RPS | 1,000 RPS | ⚠️ Partial |
| **2 Pods RPS** | ~1,900 RPS | 2,000 RPS | ⚠️ Partial |
| **4 Pods RPS** | ~3,600 RPS | 4,000 RPS | ⚠️ Partial |
| **6 Pods RPS** | ~4,800 RPS | 6,000 RPS | ⚠️ Partial |
| **Target RPS** | 4,800 RPS | 10,000 RPS | 🔴 Not met |
| **Concurrent Users** | Not tested | 50,000 | 🔴 Not tested |

### 3.3 Resource Utilization Targets

| Resource | Baseline | Under Load | Max Capacity |
|----------|----------|-----------|--------------|
| **CPU (per pod)** | 10% | 70% | 250m (1/4 core) |
| **Memory (per pod)** | 256Mi | 400Mi | 512Mi |
| **DB Connections** | 10 | 50 | 100 |
| **Redis Memory** | 50MB | 200MB | 512MB |
| **Network I/O** | Low | Moderate | 1 Gbps |

---

## 4. Benchmark Results

### 4.1 Current Performance Claims

From `README.md` Performance section:

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **Echo p95** | 5004ms | ~10ms | **500x** |
| **Error Rate** | 100% | 0% | Fixed |
| **Throughput** | ~0 RPS | ~950 RPS | **Restored** |

**Root Cause Fixed**: `requests.post()` blocking async event loop → `httpx.AsyncClient`

### 4.2 Horizontal Scaling Results

| Pods | p95 Latency | Throughput | Efficiency |
|------|-------------|------------|------------|
| **2 pods** | ~12ms | **~1,900 RPS** | 95% |
| **4 pods** | ~14ms | **~3,600 RPS** | 90% |
| **6 pods** | ~18ms | **~4,800 RPS** | 80% |

**Target**: 1000+ RPS ✅ (2 pods = ~1,900 RPS)

### 4.3 Layer Profiling

| Component | Overhead | Status |
|-----------|----------|--------|
| **Pydantic Validation** | ~15% | Acceptable |
| **Redis Roundtrip** | ~2ms | Excellent |
| **Middleware Stack** | ~25ms | Normal (6 layers + DB health) |
| **PostgreSQL Query** | ~5-50ms | Depends on query |
| **LLM API Call** | 1-5s | External dependency |

### 4.4 Debug Endpoint Performance

| Endpoint | Purpose | Expected RPS | Use |
|----------|---------|--------------|-----|
| `/debug/echo` | Pure FastAPI + ORJSON | 800-1500 RPS | Baseline |
| `/debug/db-ping` | DB roundtrip | 400-800 RPS | DB latency |
| `/debug/redis-ping` | Redis roundtrip | 1000+ RPS | Cache latency |
| `/debug/full` | Full stack | 200-400 RPS | Real-world |
| `/debug/raw` | Raw Starlette | Compare to /echo | Overhead |

---

## 5. Load Testing Infrastructure

### 5.1 Locust Configuration

```python
# tests/load/locustfile_advanced.py

@dataclass
class LLMMetrics:
    ttft_ms: float  # Time to First Token
    itl_ms: float   # Inter-Token Latency
    total_tokens: int
    total_time_ms: float

class CampaignUser(HttpUser):
    wait_time = between(1, 3)
    
    @task(3)
    def generate_campaign(self):
        """Campaign generation with LLM metrics."""
        response = self.client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": random.choice(CITIES),
                "business_type": random.choice(BUSINESSES),
                "festival": random.choice(FESTIVALS),
                "budget": 25000,
                "languages": ["hindi"],
            }
        )
        
    @task(5)
    def health_check(self):
        """Health check endpoint."""
        self.client.get("/health/ready")
        
    @task(1)
    def generate_stream(self):
        """Streaming campaign generation."""
        response = self.client.post(
            "/api/v1/campaigns/generate/stream",
            json={...},
            stream=True
        )
        # Measure TTFT and ITL
```

### 5.2 Load Test Execution

```bash
# Basic load test
locust -f tests/load/locustfile.py \
  --host http://localhost:8000 \
  --headless \
  -u 100 \
  -r 10 \
  --run-time 60s

# Advanced load test with LLM metrics
locust -f tests/load/locustfile_advanced.py \
  --host http://localhost:8000 \
  --headless \
  -u 1000 \
  -r 100 \
  --run-time 300s \
  --csv=load_test_results

# Distributed load test (multiple workers)
locust -f tests/load/locustfile_advanced.py \
  --master \
  --host http://api.bharatmarket.ai

# On worker machines
locust -f tests/load/locustfile_advanced.py \
  --worker \
  --master-host=<master-ip>
```

### 5.3 Cache Stampede Testing

```python
# tests/load/test_cache_stampede.py

async def test_cache_stampede_prevention():
    """
    Simulates 100 concurrent requests for the same cache key.
    Only 1 should hit the backend, others should wait.
    """
    # Implementation tests cache lock mechanism
```

---

## 6. Resource Usage Monitoring

### 6.1 Prometheus Metrics

| Metric | Query | Alert Threshold |
|--------|-------|-----------------|
| **Request Rate** | `rate(http_requests_total[5m])` | N/A |
| **Latency p95** | `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))` | > 500ms |
| **Latency p99** | `histogram_quantile(0.99, rate(http_request_duration_seconds_bucket[5m]))` | > 1s |
| **Error Rate** | `rate(http_requests_total{status=~"5.."}[5m])` | > 0.1% |
| **CPU Usage** | `container_cpu_usage_seconds_total` | > 80% |
| **Memory Usage** | `container_memory_usage_bytes` | > 80% |
| **DB Connections** | `postgresql_stat_activity_count` | > 80 |
| **Redis Latency** | `redis_latency_microseconds` | > 10ms |
| **Event Loop Lag** | `event_loop_lag_seconds` | > 50ms |

### 6.2 Grafana Dashboards

| Dashboard | Purpose | Panels |
|-----------|---------|--------|
| **API Overview** | General health | RPS, latency, errors |
| **Performance Deep Dive** | Per-endpoint | p50/p95/p99 by endpoint |
| **Resource Utilization** | Infrastructure | CPU, memory, network |
| **Database Performance** | PostgreSQL | Queries, connections, locks |
| **Cache Performance** | Redis | Hit rate, latency, memory |
| **LLM Performance** | External APIs | TTFT, ITL, token rate |

### 6.3 Custom Metrics Implementation

```python
# backend/observability/metrics.py

from prometheus_client import Counter, Histogram, Gauge, generate_latest

# Request metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'Request duration', ['endpoint'])

# Custom metrics
EVENT_LOOP_LAG = Gauge('event_loop_lag_seconds', 'Event loop lag')
REDIS_LATENCY = Gauge('redis_latency_microseconds', 'Redis operation latency')
CACHE_HITS = Counter('cache_hits_total', 'Cache hits', ['tier'])
CACHE_MISSES = Counter('cache_misses_total', 'Cache misses', ['tier'])

LLM_TTFT = Histogram('llm_ttft_seconds', 'Time to first token')
LLM_ITL = Histogram('llm_itl_seconds', 'Inter-token latency')
LLM_TOKENS = Counter('llm_tokens_total', 'Total tokens generated')
```

---

## 7. Throttling & Failover Behaviors

### 7.1 Rate Limiting

| Tier | Limit | Window | Implementation |
|------|-------|--------|---------------|
| **Anonymous** | 10 req/min | 60s | IP-based |
| **Authenticated** | 100 req/min | 60s | User-based |
| **API Key** | 1000 req/min | 60s | Key-based |
| **Admin** | 10,000 req/min | 60s | Role-based |

**Implementation**: `backend/api/middleware.py` - Redis-backed sliding window

### 7.2 Circuit Breakers

| Service | Failure Threshold | Recovery Time | Fallback |
|---------|------------------|---------------|----------|
| **TimeGPT** | 5 failures | 30s | Statistical model |
| **Gemini** | 3 failures | 60s | Mock response |
| **PostgreSQL** | N/A | N/A | Read-only mode |
| **Redis** | N/A | N/A | SQLite cache |
| **Neo4j** | 3 failures | 30s | Simulation mode |

**Implementation**: `tenacity` library with exponential backoff

### 7.3 Graceful Degradation

| Dependency | Failure Mode | Degraded Behavior |
|------------|-------------|-------------------|
| **Redis** | Unavailable | Use SQLite L3 cache (slower) |
| **Neo4j** | Unavailable | Statistical attribution (less accurate) |
| **TimeGPT** | API error | XGBoost local prediction (less accurate) |
| **Gemini** | API error | Template-based response (static) |
| **PostgreSQL** | Unavailable | 503 Service Unavailable |

---

## 8. Performance Optimization History

### 8.1 2026 Performance Fixes

| Issue | Solution | Impact |
|-------|----------|--------|
| **Event loop blocking** | `requests` → `httpx.AsyncClient` | 500x latency improvement |
| **Health check overhead** | Mount health endpoints before middleware | 98% reduction (14 → 0 layers) |
| **Middleware bloat** | Remove non-critical middleware from global stack | 42 objects/request |
| **Test startup** | Deferred DI registration | 70% faster (421s → 60s) |
| **DB connection churn** | Connection pooling | TBD |

### 8.2 Remaining Optimizations

| Optimization | Expected Impact | Priority |
|-------------|-----------------|----------|
| **DB query optimization** | 20% latency reduction | P1 |
| **Redis pipeline batching** | 30% throughput increase | P1 |
| **Response caching** | 50% cache hit rate | P2 |
| **Image optimization** | 30% payload reduction | P2 |
| **HTTP/2 push** | 20% latency reduction | P3 |
| **CDN optimization** | 40% cache hit rate | P2 |

---

## 9. Evidence Collection

### 9.1 Performance Test Artifacts

| Artifact | Command/Location | Retention |
|----------|-----------------|-----------|
| **Load test results** | `locust --csv=results` | 90 days |
| **Benchmark results** | `pytest-benchmark` | 90 days |
| **Profiling data** | `py-spy` / `pyinstrument` | 30 days |
| **Metrics snapshots** | Grafana dashboards | 1 year |
| **Performance reports** | `docs/performance/` | Permanent |

### 9.2 Performance Regression Detection

| Method | Tool | Threshold | Action |
|--------|------|-----------|--------|
| **CI benchmark** | `pytest-benchmark` | > 10% regression | Fail build |
| **Daily load test** | Locust | > 20% regression | Alert |
| **Weekly soak test** | Locust | Memory growth > 10% | Alert |
| **APM comparison** | GlitchTip | p95 > 500ms | Alert |

---

## 10. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| **Load Testing** | 25% | 50 | 90% | 🔴 |
| **Latency Targets** | 25% | 60 | 85% | 🟡 |
| **Throughput** | 20% | 50 | 80% | 🔴 |
| **Resource Monitoring** | 15% | 70 | 85% | 🟡 |
| **Failover/Degradation** | 15% | 65 | 80% | 🟡 |
| **TOTAL** | 100% | **57** | **85%** | **🔴** |

---

## 11. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| PERF-001 | Run and document 10k RPS load test | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| PERF-002 | Add k6 load testing to CI | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| PERF-003 | Optimize DB queries (slow query log) | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| PERF-004 | Implement response caching strategy | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| PERF-005 | Add Grafana latency SLO dashboards | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| PERF-006 | Conduct spike testing | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| PERF-007 | Document capacity planning guide | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| PERF-008 | Implement Redis pipelining | <OWNER> | P2 | <DATE> | 🔴 Not Started |

---

## 12. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Performance Engineer | | | |
| SRE Lead | | | |
| Engineering Lead | | | |
| Product Owner | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 2 weeks>
