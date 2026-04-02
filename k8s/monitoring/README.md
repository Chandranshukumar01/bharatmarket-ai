# BharatMarket AI - Complete Observability Stack

**Production-grade observability with Prometheus, Grafana, OpenTelemetry, eBPF profiling, and Chaos Engineering.**

---

## Overview

This observability stack provides **three-layer visibility** (Metrics → Traces → Profiles) plus **chaos validation** for p999 tail latency resilience.

```
┌─────────────────────────────────────────────────────────────┐
│                    OBSERVABILITY LAYER                       │
├─────────────────────────────────────────────────────────────┤
│  Metrics      │  Traces        │  Profiles      │  Chaos   │
│  ─────────    │  ───────       │  ────────      │  ─────   │
│  Prometheus   │  Jaeger        │  Parca         │  Suite   │
│  Grafana      │  OTel Collector│  Pixie         │  (6 scenarios)│
├───────────────┴────────────────┴────────────────┴───────────┤
│                    ALERTING LAYER                            │
│  Prometheus Alert Rules → Alertmanager → Slack/PagerDuty    │
└─────────────────────────────────────────────────────────────┘
```

---

## Quick Start

```bash
# Deploy entire observability stack
kubectl apply -k k8s/

# Access dashboards
kubectl port-forward -n monitoring svc/grafana 3000:3000
# Open: http://localhost:3000 (admin/admin123)

# Access Jaeger traces
kubectl port-forward -n monitoring svc/jaeger-query 16686:16686
# Open: http://localhost:16686

# Access Parca profiles
kubectl port-forward -n monitoring svc/parca 7070:7070
# Open: http://localhost:7070
```

---

## Architecture

### Phase 1: Metrics (Prometheus + Grafana)

**Components:**
- Prometheus (scrape + storage)
- Grafana (6 dashboards)
- kube-state-metrics (K8s object metrics)
- Custom app metrics (8 metrics)

**Dashboards:**
1. **RED Method** - Rate, Error, Duration by endpoint
2. **Infrastructure** - CPU, Memory, HPA status
3. **Tail Latency** - p999 focus with event loop lag
4. **Distributed Tracing** - OTel pipeline metrics
5. **eBPF Profiling** - Parca + Pixie metrics
6. **Chaos Engineering** - p999 validation results

**Key Metrics:**
- `http_request_duration_seconds` - HTTP latency
- `event_loop_lag_seconds` - Async health
- `redis_latency_ms` - Cache performance
- `connection_pool_usage` - Pool saturation
- `queue_wait_time_ms` - Queueing analysis
- `db_query_latency_ms` - Database latency
- `cache_operations_total` - Hit/miss tracking

### Phase 2: Tracing (OpenTelemetry + Jaeger)

**Components:**
- OTel Collector (tail-based sampling)
- Jaeger All-in-One (trace storage)
- Auto-instrumentation (FastAPI, Redis, HTTPX, SQLAlchemy)

**Sampling Strategy:**
- 10% probabilistic (normal traces)
- 100% errors and slow traces (>1s)
- 0% health checks

**Trace-to-Log Correlation:**
Every log entry includes `trace_id` for cross-referencing.

### Phase 3: eBPF Profiling (Parca + Pixie)

**Components:**
- Parca (continuous CPU/memory profiling)
- Pixie (kernel-level network/syscall visibility)
- pprof endpoints (`/debug/pprof/`)

**Use Cases:**
- p999 tail latency root cause analysis
- CPU hotspot identification
- Network retransmit detection
- Syscall latency analysis

### Phase 4: Chaos Engineering

**Scenarios (6 p999 validators):**
1. Connection Pool Exhaustion
2. Event Loop Saturation
3. Redis Tail Latency
4. CPU Contention
5. Network Jitter
6. GC Pause Spikes

**Golden Rule:** p999 is caused by rare queueing + contention events, NOT average behavior.

---

## File Structure

```
k8s/
├── kustomization.yaml              # Single-command deploy
├── monitoring/
│   ├── namespace.yaml              # monitoring namespace
│   ├── prometheus-rbac.yaml        # ServiceAccount + ClusterRole
│   ├── prometheus-config.yaml      # Scrape configuration
│   ├── prometheus-deployment.yaml  # Prometheus server
│   ├── prometheus-alerts.yaml      # Alert rules
│   ├── grafana-datasources.yaml    # Prometheus datasource
│   ├── grafana-dashboards.yaml     # 3 dashboards (RED, Infra, Tail)
│   ├── grafana-dashboard-tracing.yaml
│   ├── grafana-dashboard-ebpf.yaml
│   ├── grafana-dashboard-chaos.yaml
│   ├── grafana-deployment.yaml     # Grafana server
│   ├── kube-state-metrics.yaml     # K8s metrics
│   ├── servicemonitor.yaml         # Auto-discovery
│   ├── otel-collector-rbac.yaml    # OTel permissions
│   ├── otel-collector-config.yaml  # OTel pipeline config
│   ├── otel-collector-deployment.yaml
│   ├── jaeger-deployment.yaml      # Jaeger all-in-one
│   ├── parca-deployment.yaml       # Continuous profiling
│   ├── pixie-deployment.yaml       # eBPF visibility
│   ├── alertmanager-config.yaml    # Alert routing
│   ├── alertmanager-deployment.yaml # Alertmanager server
│   ├── prometheus-alerts-p999-slo.yaml # NEW: p999 anomaly + SLO alerts
│   └── PHASE1-4_SUMMARY.md         # Implementation docs
├── chaos/
│   ├── namespace.yaml              # chaos-testing namespace
│   ├── jobs.yaml                   # Chaos test jobs
│   └── resource-chaos.yaml         # CPU/memory/network chaos
└── README.md                       # This file

backend/observability/
├── metrics.py                      # Custom Prometheus metrics
├── auto_instrumentation.py         # OTel auto-instrumentation
├── tracing.py                      # BharatMarketTracer
├── profiling.py                    # pprof endpoints
└── middleware.py                   # Request logging with trace_id

backend/tests/chaos/
└── chaos_suite.py                  # 6-scenario chaos suite

docs/
├── runbooks/
│   ├── README.md
│   ├── observability-alerts.md
│   ├── performance-issues.md
│   └── incident-response/          # NEW: Incident response templates
├── production-readiness-checklist.md # NEW: 8-category readiness review
└── on-call-runbook-template.md       # NEW: Incident response guide         # Alert runbooks         # Alert runbooks
```

---

## Deployment

### Single-Command Deploy

```bash
kubectl apply -k k8s/
```

### Phase-by-Phase Deploy

```bash
# Phase 1: Metrics
kubectl apply -f k8s/monitoring/namespace.yaml
kubectl apply -f k8s/monitoring/prometheus-rbac.yaml
kubectl apply -f k8s/monitoring/prometheus-config.yaml
kubectl apply -f k8s/monitoring/prometheus-deployment.yaml
kubectl apply -f k8s/monitoring/grafana-*.yaml
kubectl apply -f k8s/monitoring/kube-state-metrics.yaml

# Phase 2: Tracing
kubectl apply -f k8s/monitoring/otel-collector-*.yaml
kubectl apply -f k8s/monitoring/jaeger-deployment.yaml

# Phase 3: eBPF
kubectl apply -f k8s/monitoring/parca-deployment.yaml
kubectl apply -f k8s/monitoring/pixie-deployment.yaml

# Phase 4: Chaos
kubectl apply -f k8s/chaos/

# Alerting
kubectl apply -f k8s/monitoring/prometheus-alerts.yaml
kubectl apply -f k8s/monitoring/alertmanager-*.yaml
```

### Verify Deployment

```bash
# Check all pods
kubectl get pods -n monitoring
kubectl get pods -n chaos-testing
kubectl get pods -n pl  # Pixie

# Check services
kubectl get svc -n monitoring

# Check Prometheus targets
kubectl port-forward -n monitoring svc/prometheus 9090:9090
# Open http://localhost:9090/targets
```

---

## Configuration

### Alertmanager Secrets

```bash
# Create secret for notifications
kubectl create secret generic alertmanager-secrets \
  --from-literal=slack-webhook-url='https://hooks.slack.com/services/YOUR/WEBHOOK/URL' \
  --from-literal=pagerduty-key='your-pagerduty-service-key' \
  --from-literal=smtp-password='your-smtp-password' \
  -n monitoring
```

### Grafana Password

Default: `admin/admin123`

Change in production:
```bash
kubectl exec -it -n monitoring deploy/grafana -- grafana-cli admin reset-admin-password 'NEW_PASSWORD'
```

### Pixie Configuration

Pixie requires privileged access. Ensure your cluster allows privileged pods:

```bash
# Check if Pixie PEMs are running
kubectl get pods -n pl

# View Pixie data (requires px CLI)
px run px/cluster
px run px/http_data
```

---

## Access Points

| Service | URL | Default Credentials |
|---------|-----|---------------------|
| Grafana | http://localhost:3000 | admin/admin123 |
| Prometheus | http://localhost:9090 | N/A |
| Jaeger | http://localhost:16686 | N/A |
| Parca | http://localhost:7070 | N/A |
| Alertmanager | http://localhost:9093 | N/A |
| Pixie CLI | `px run px/cluster` | N/A |

**Port-forward commands:**
```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000 &
kubectl port-forward -n monitoring svc/prometheus 9090:9090 &
kubectl port-forward -n monitoring svc/jaeger-query 16686:16686 &
kubectl port-forward -n monitoring svc/parca 7070:7070 &
```

---

## Alerting

### Alert Rules

Located in `k8s/monitoring/prometheus-alerts.yaml`:

| Alert | Severity | Condition |
|-------|----------|-----------|
| HighP99Latency | warning | p99 > 100ms |
| P999TailLatencyDegradation | warning | p999/p95 > 5x |
| EventLoopBlocked | warning | lag > 50ms |
| HighErrorRate | warning | errors > 1% |
| CriticalErrorRate | critical | errors > 5% |
| RedisHighLatency | warning | p99 > 50ms |
| RedisConnectionPoolExhausted | critical | usage > 90% |
| PodCrashLooping | critical | pod restarting |s
| ChaosSuiteStalled | info | chaos tests not run in 1h |

### Notification Channels

- **Critical** → PagerDuty + Slack #incidents + Email
- **Warning** → Slack #alerts-warnings
- **Platform Team** → Slack #team-platform

---

## Usage

### Run Chaos Tests

```bash
# Full chaos suite
kubectl apply -f k8s/chaos/jobs.yaml
kubectl wait --for=condition=complete job/chaos-suite-full -n chaos-testing --timeout=10m
kubectl logs -n chaos-testing job/chaos-suite-full

# Individual scenarios
kubectl apply -f k8s/chaos/resource-chaos.yaml
```

### Local Development

```bash
# Run chaos suite locally
cd backend/tests/chaos
py -3.12 chaos_suite.py

# Run with custom target
py -3.12 -c "
import asyncio
from chaos_suite import ChaosEngineeringSuite
suite = ChaosEngineeringSuite('http://localhost:8000')
asyncio.run(suite.test_connection_pool_exhaustion())
"
```

### View Traces

1. Find a trace ID in logs:
```bash
kubectl logs -l app=bharatmarket-ai-api | grep trace_id
```

2. Search in Jaeger:
- Open http://localhost:16686
- Paste trace ID in search box

### View Profiles

1. Open Parca: http://localhost:7070
2. Select time range
3. View flame graphs for CPU/memory

### Query Pixie

```bash
# Install px CLI
brew install pixie-labs/pixie/px

# Run queries
px run px/cluster
px run px/http_data
px run px/slow_http_requests
```

---

## Troubleshooting

### Prometheus Not Scraping

```bash
# Check targets
kubectl port-forward -n monitoring svc/prometheus 9090:9090
# Open http://localhost:9090/targets

# Check pod annotations
kubectl get pod -l app=bharatmarket-ai-api -o yaml | grep prometheus.io
```

### Jaeger Not Receiving Traces

```bash
# Check OTel Collector
kubectl logs -n monitoring -l app=otel-collector

# Check exporter queue
# Query: otelcol_exporter_queue_size
```

### Pixie Not Working

```bash
# Check PEM DaemonSet
kubectl get pods -n pl
kubectl logs -n pl -l app=vizier-pem

# Check privileged access
kubectl auth can-i use podsecuritypolicies privileged --as=system:serviceaccount:pl:pixie-service-account
```

### Alerts Not Firing

```bash
# Check Alertmanager
kubectl port-forward -n monitoring svc/alertmanager 9093:9093
# Open http://localhost:9093

# Check alert rules
kubectl exec -it -n monitoring deploy/prometheus -- promtool check rules /etc/prometheus/alerts.yml
```

---

## Production Checklist

- [ ] Change Grafana default password
- [ ] Configure Alertmanager secrets (Slack, PagerDuty)
- [ ] Verify Prometheus retention (15d)
- [ ] Configure Jaeger persistence (Elasticsearch for production)
- [ ] Set up Pixie Cloud or verify standalone mode
- [ ] Test chaos scenarios in stalg ✅ See `docs/on-call-runbook-tempiate.md`ng
- [x] Document runbooks fos ✅ `k8r/monitoring/grafana-dashboard-slo.yaml` on-call
- [ ] Set up SLO dashboards
- [ ] Configure backup for Prometheus data
- [ ] Review RBAC permissions

---

## SLOs (Service Level Objectives)

| Metric | Target | Measurement |
|--------|--------|-------------|
| p95 Latency | < 20ms | Prometheus histogram |
| p99 Latency | < 50ms | Prometheus histogram |
| p999 Latency | < 100ms | Prometheus histogram |
| Error Rate | < 0.1% | http_requests_total |
| Availability | 99.9% | Uptime probe |
| Trace Sampling | 10% | otelcol_receiver_accepted_spans |
| Alert Response | < 5min | PagerDuty acknowledgment |

---

## Runbooks

### Core Runbooks
- **Observability Alerts:** `docs/runbooks/observability-alerts.md`
  - HighP99Latency / CriticalP999Latency response
  - EventLoopBlocked diagnosis
  - HighErrorRate investigation
  - Redis troubleshooting
  - HPA scaling issues
  - Pod crash debugging
  - OTel/Jaeger issues

### Operational Templates (NEW)
- **Production Readiness Checklist:** `docs/production-readiness-checklist.md`
  - 8-category readiness review
  - Ownership & on-call verification
  - Observability & SLO validation
  - Deployment safety checks
  - Security & compliance verification

- **On-Call Runbook Template:** `docs/on-call-runbook-template.md`
  - Symptom-based incident response
  - Diagnostic commands
  - Escalation procedures
  - Post-incident activities
  - Severity definitions (SEV-0 to SEV-3)

---

## References

- **Original Plan:** `C:\Users\Extra\.windsurf\plans\observability-chaos-stack-d95de8.md`
- **Phase Summaries:**
  - Phase 1: `k8s/monitoring/PHASE1_SUMMARY.md`
  - Phase 2: `k8s/monitoring/PHASE2_SUMMARY.md`
  - Phase 3: `k8s/monitoring/PHASE3_SUMMARY.md`
  - Phase 4: `k8s/monitoring/PHASE4_SUMMARY.md`
- **Alert Runbooks:** `docs/runbooks/observability-alerts.md`

---

## Support

- **Platform Team:** #team-platform on Slack
- **On-Call:** oncall-platform@bharatmarket-ai.local
- **Incidents:** #incidents on Slack (critical only)


**Version:** 2026.4.0  
**Last Updated:** April 2026  
**Status:** Production Ready
**Version:** 2026.4.0  
**Last Updated:** April 2026  
**Status:** Production Ready
