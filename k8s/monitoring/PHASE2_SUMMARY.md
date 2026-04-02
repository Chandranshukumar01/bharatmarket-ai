# Phase 2 Implementation Summary: Distributed Tracing (OpenTelemetry)

**Status:** ✅ COMPLETE  
**Date:** April 2026  
**Target:** BharatMarket AI Observability Stack

---

## What Was Delivered

### 1. OpenTelemetry Collector

**Files Created:**
- `k8s/monitoring/otel-collector-config.yaml` - Full collector configuration:
  - OTLP receivers (gRPC:4317, HTTP:4318)
  - Batch processor with tail-based sampling
  - Jaeger and Prometheus exporters
  - Memory limiter for protection
  - 10% probabilistic sampling + error/slow trace capture
- `k8s/monitoring/otel-collector-rbac.yaml` - ServiceAccount and ClusterRole
- `k8s/monitoring/otel-collector-deployment.yaml` - Deployment with:
  - otel/opentelemetry-collector-contrib:0.96.0
  - Health checks on :13133
  - Zpages for debugging on :55679
  - 512Mi memory limit

**Key Features:**
- Tail-based sampling: Captures all errors and >1s traces
- Probabilistic sampling: 10% default for normal traces
- Health checks excluded from sampling (0%)
- Dual OTLP endpoint support

### 2. Jaeger Trace Storage

**Files Created:**
- `k8s/monitoring/jaeger-deployment.yaml` - All-in-one deployment:
  - jaegertracing/all-in-one:1.54
  - In-memory storage (50K traces)
  - OTLP gRPC/HTTP endpoints
  - Legacy Jaeger ports (thrift, binary)
  - Sampling strategies ConfigMap
  - Query UI on :16686
  - Ingress for external access

**Key Features:**
- Memory-based storage (upgrade to Elasticsearch for production)
- Per-service sampling configuration
- Zipkin compatibility
- 0% sampling for health checks

### 3. Application Auto-Instrumentation

**Files Created:**
- `backend/observability/auto_instrumentation.py` - Comprehensive instrumentation:
  - FastAPI (excludes health checks)
  - Redis (all operations)
  - HTTPX (outbound HTTP)
  - SQLAlchemy (DB queries)
  - AsyncPG (PostgreSQL)
  - Graceful degradation if packages unavailable
  - Configurable sampling rate
  - Trace ID extraction

**Files Modified:**
- `backend/api/main.py`:
  - Added comprehensive auto-instrumentation initialization
  - Replaced basic FastAPIInstrumentor with full stack
  - 10% sampling rate for production

- `backend/observability/middleware.py`:
  - Added `trace_id` to all HTTP request logs
  - Import from auto_instrumentation for correlation

### 4. Trace-to-Log Correlation

**Implementation:**
- Every log entry now includes `trace_id` field
- Use trace ID from logs to search in Jaeger UI
- Three-pillar correlation: Metrics → Traces → Logs

### 5. Grafana Dashboard

**File Created:**
- `k8s/monitoring/grafana-dashboard-tracing.yaml` - 8 panels:
  - Trace Overview with Jaeger link
  - Trace Rate (traces/min)
  - Dropped Spans alert
  - OTel Collector Queue Size
  - Export Success Rate
  - Span Processing Rate
  - Exporter Performance
  - Jaeger Storage Metrics

### 6. Kustomization Integration

**File Modified:**
- `k8s/kustomization.yaml` - Added Phase 2 resources

---

## Architecture: Three-Layer Observability (Phase 1 + 2)

```
                    ┌───────────────┐
                    │    Grafana    │  ← 4 Dashboards
                    └───────┬───────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
   Prometheus        OpenTelemetry            eBPF
   (metrics)           (tracing)            (profiling)
        │                   │                   │
        │              ┌────┴────┐              │
        │              │         │              │
        │         Jaeger    Collector         │
        │         (storage)   (pipeline)      │
        │              │         │              │
        └──────────────┴────┬────┴──────────────┘
                            │
                    FastAPI + OTel SDK
                    (auto-instrumented)
```

---

## Access Points

| Service | URL | Purpose |
|---------|-----|---------|
| Grafana | http://grafana.bharatmarket-ai.local | All dashboards |
| Prometheus | http://prometheus:9090 | Metrics query |
| Jaeger UI | http://jaeger.bharatmarket-ai.local | Trace search |
| OTel Zpages | http://otel-collector:55679 | Collector debug |

## Deploy

```bash
# Deploy entire observability stack
kubectl apply -k k8s/

# Port-forward for local access
kubectl port-forward -n monitoring svc/jaeger-query 16686:16686
# Open: http://localhost:16686

# View traces by trace_id from logs
kubectl logs -l app=bharatmarket-ai-api | grep trace_id
# Then search trace_id in Jaeger UI
```

---

## Trace Flow

1. **Request enters** → FastAPI auto-instrumentation creates root span
2. **Redis call** → RedisInstrumentor creates child span
3. **HTTPX call** → HTTPXClientInstrumentor creates child span  
4. **DB query** → SQLAlchemyInstrumentor creates child span
5. **Spans exported** → OTel Collector batches and samples
6. **Jaeger storage** → Traces stored in memory
7. **Log correlation** → trace_id injected into all logs

---

## Sampling Strategy

| Scenario | Sampling Rate |
|----------|---------------|
| Health checks | 0% (excluded) |
| Normal requests | 10% |
| Error responses | 100% |
| Slow requests (>1s) | 100% |
| Custom spans | Inherit parent |

---

## Production SLOs (Updated)

| Metric | Target | Status |
|--------|--------|---------|
| p95 latency | < 20ms | ✅ ~10ms (Phase 1) |
| p99 latency | < 50ms | 🎯 Tracing helps identify |
| p999 latency | < 100ms | 🎯 Phase 3 (eBPF) |
| Trace sampling | 10% | ✅ Configured |
| Export success | > 99% | ✅ Monitored |

---

## Next Steps (Phase 3)

**eBPF Profiling with Pixie/Parca:**
1. Deploy Parca for continuous CPU profiling
2. Deploy Pixie for network-level visibility
3. Correlate profiles with traces for p999 analysis
4. Kernel-level syscall and scheduler monitoring

**When to Proceed:**
- Need to answer "WHY is it slow" (kernel-level visibility)
- Investigating p999 tail latency root causes
- CPU profiling shows hotspots in production

---

## References

- **Original Plan:** `C:\Users\Extra\.windsurf\plans\observability-chaos-stack-d95de8.md`
- **Phase 1 Summary:** `k8s/monitoring/PHASE1_SUMMARY.md`
- **Jaeger Docs:** https://www.jaegertracing.io/docs/
- **OTel Collector:** https://opentelemetry.io/docs/collector/
