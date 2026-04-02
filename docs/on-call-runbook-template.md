# On-Call Incident Runbook Template

## BharatMarket AI - Incident Response Guide

**Service:** `<SERVICE_NAME>`  
**Version:** 1.0  
**Last Updated:** 2026-04-01  
**On-Call Channel:** `#<ALERT_CHANNEL>`  
**Escalation:** `<ESCALATION_POLICY_LINK>`

---

## Quick Reference

| Resource | Link |
|----------|------|
| Grafana Dashboards | `<GRAFANA_DASHBOARD_LINK>` |
| Jaeger Traces | `<JAEGER_UI_LINK>` |
| Prometheus | `<PROMETHEUS_UI_LINK>` |
| Service Logs | `<LOGGING_UI_LINK>` |
| PagerDuty | `<PAGERDUTY_LINK>` |
| Slack Channel | `#<INCIDENT_CHANNEL>` |

---

## Severity Definitions

| Severity | Criteria | Response Time | Actions |
|----------|----------|---------------|---------|
| **SEV-0 (Critical)** | Complete outage, data loss, security breach | 15 min | All hands, exec notification |
| **SEV-1 (Major)** | Significant degradation, >50% users affected | 30 min | Page on-call, war room |
| **SEV-2 (Minor)** | Partial degradation, workarounds exist | 2 hours | Ticket tracking, next business day |
| **SEV-3 (Low)** | Cosmetic issues, monitoring noise | 24 hours | Backlog prioritization |

---

## Incident Response Workflow

### 1. Triage (First 5 minutes)

```
1. Acknowledge alert in PagerDuty/Slack
2. Check #<INCIDENT_CHANNEL> for related issues
3. Determine severity (SEV-0 to SEV-3)
4. Start incident thread/document
5. If SEV-0 or SEV-1: Initiate war room (Zoom/Meet)
```

### 2. Diagnosis (Next 15 minutes)

- [ ] Check Grafana dashboards (RED method)
- [ ] Review recent deployments/changes
- [ ] Examine logs for errors
- [ ] Check Jaeger traces for slow requests
- [ ] Verify dependent services health

### 3. Mitigation (Immediate)

**If root cause identified:**
- Apply targeted fix
- Monitor recovery metrics

**If root cause unclear:**
- Apply safe mitigations (rollback, scale up, circuit break)
- Continue investigation

### 4. Resolution & Post-Incident

- [ ] Confirm metrics returned to normal
- [ ] Close incident in tracking tool
- [ ] Schedule post-mortem (within 24h for SEV-0/1)
- [ ] Document lessons learned

---

## Symptom-Based Runbooks

### 🔴 High Error Rate Alert

**Symptom:** `HighErrorRate` or `CriticalErrorRate` firing

**Quick Checks:**
```bash
# Check error rate by status code
kubectl logs -l app=<SERVICE> -n <NAMESPACE> | grep ERROR | tail -50

# Check for recent deployments
kubectl get pods -n <NAMESPACE> -o wide | grep <SERVICE>

# Check dependent services
kubectl get pods -n <DEPENDENCY_NS>
```

**Dashboard Checks:**
1. Open `<GRAFANA_DASHBOARD_LINK>` → RED Method panel
2. Check error rate by endpoint
3. Look for correlation with deployments

**Common Causes:**
- Recent bad deployment → **Rollback**
- Database connection issues → **Check DB health**
- Dependency failure → **Check circuit breaker status**

**Mitigation:**
```bash
# Rollback to previous version
kubectl rollout undo deployment/<SERVICE> -n <NAMESPACE>

# Or scale up if resource exhaustion
kubectl scale deployment/<SERVICE> --replicas=10 -n <NAMESPACE>
```

**Escalation:** If error rate > 10% for > 5 min → SEV-1

---

### 🔴 High Latency Alert (p99/p999)

**Symptom:** `HighP99Latency`, `CriticalP999Latency`, or `P999LatencySpike` firing

**Quick Checks:**
```bash
# Check event loop lag
curl http://<SERVICE>:<PORT>/health/metrics/custom | grep event_loop_lag

# Check Redis latency
curl http://<SERVICE>:<PORT>/health/metrics/custom | grep redis_latency

# Check connection pool
curl http://<SERVICE>:<PORT>/health/metrics/custom | grep connection_pool
```

**Dashboard Checks:**
1. `<GRAFANA_DASHBOARD_LINK>` → Tail Latency panel
2. Check p95 vs p99 vs p999 divergence
3. Look at resource utilization (CPU/memory)

**Trace Analysis:**
1. Open `<JAEGER_UI_LINK>`
2. Filter traces by duration > 100ms
3. Identify slow spans

**Common Causes:**
- Event loop blocking → **Check for sync I/O**
- Redis slow → **Lower timeout, check circuit breaker**
- DB slow → **Check query performance, add indexes**
- Resource saturation → **Scale up**

**Mitigation:**
```bash
# If event loop blocking suspected, restart pods
kubectl rollout restart deployment/<SERVICE> -n <NAMESPACE>

# If resource saturation
kubectl top pods -n <NAMESPACE>
kubectl scale deployment/<SERVICE> --replicas=<HIGHER> -n <NAMESPACE>
```

**Escalation:** If p999 > 500ms for > 10 min → SEV-1

---

### 🔴 Event Loop Blocking

**Symptom:** `EventLoopBlocked` or `EventLoopLagAnomaly` firing

**Quick Checks:**
```bash
# Get event loop lag metric
curl -s http://<SERVICE>:<PORT>/health/metrics/custom | grep event_loop_lag_seconds

# Check for high CPU usage
kubectl top pods -n <NAMESPACE> | grep <SERVICE>
```

**Common Causes:**
- Synchronous I/O in async context
- CPU-intensive computation without `run_in_executor`
- Blocking database queries

**Mitigation:**
1. Identify blocking code from logs/traces
2. If recently deployed: **Rollback**
3. If ongoing issue: **Restart pods** (temporary)
4. Code fix required for permanent resolution

**Escalation:** If lag > 100ms sustained → SEV-1

---

### 🔴 Database Connection Pool Exhaustion

**Symptom:** `RedisConnectionPoolExhausted` or database connection errors

**Quick Checks:**
```bash
# Check connection pool metrics
curl http://<SERVICE>:<PORT>/health/metrics/custom | grep connection_pool

# Check Redis/DB health
kubectl get pods -n <DB_NAMESPACE>
kubectl logs -n <DB_NAMESPACE> -l app=<DB>
```

**Mitigation:**
```bash
# Scale DB replicas if applicable
kubectl scale deployment/<DB> --replicas=<HIGHER> -n <DB_NAMESPACE>

# Increase connection pool size (requires config change + redeploy)
```

---

### 🔴 Service Unavailable (Pod CrashLoop)

**Symptom:** `PodCrashLooping` firing, 503 errors

**Quick Checks:**
```bash
# Check pod status
kubectl get pods -n <NAMESPACE> -o wide

# Describe pod for events
kubectl describe pod <POD_NAME> -n <NAMESPACE>

# Check logs
kubectl logs <POD_NAME> -n <NAMESPACE> --previous
```

**Common Causes:**
- OOMKilled → **Increase memory limits**
- Image pull failure → **Check image tag exists**
- Config error → **Verify ConfigMap/Secrets**
- Startup probe failure → **Check dependencies**

**Mitigation:**
```bash
# If resource limits too low
kubectl edit deployment/<SERVICE> -n <NAMESPACE>
# Increase memory/CPU limits

# If config issue
kubectl get configmaps -n <NAMESPACE>
kubectl get secrets -n <NAMESPACE>
```

**Escalation:** > 50% pods down → SEV-0

---

### 🔴 Dependency Failure

**Symptom:** Upstream service errors, circuit breaker open

**Quick Checks:**
```bash
# Check dependency health
kubectl get pods -n <DEP_NS>

# Check service endpoints
kubectl get endpoints <DEP_SERVICE> -n <DEP_NS>
```

**Mitigation:**
1. Check if dependency has their own incident
2. Verify circuit breaker is tripping appropriately
3. Enable fallback if available
4. Contact dependency on-call if SEV-1+

---

## Diagnostic Commands Cheat Sheet

### Kubernetes
```bash
# Get pod logs
kubectl logs -f <pod> -n <namespace>

# Get previous container logs (after crash)
kubectl logs <pod> -n <namespace> --previous

# Execute into container
kubectl exec -it <pod> -n <namespace> -- /bin/sh

# Check resource usage
kubectl top pods -n <namespace>

# Check events
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Port forward for local debugging
kubectl port-forward <pod> <local>:<remote> -n <namespace>
```

### Metrics & Tracing
```bash
# Scrape metrics endpoint
curl http://<service>:<port>/metrics

# Check custom metrics
curl http://<service>:<port>/health/metrics/custom

# Port forward Jaeger
kubectl port-forward -n monitoring svc/jaeger-query 16686:16686

# Port forward Prometheus
kubectl port-forward -n monitoring svc/prometheus 9090:9090

# Port forward Grafana
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

### Database/Cache
```bash
# Check Redis
redis-cli -h <redis-host> ping
redis-cli -h <redis-host> info stats

# Check PostgreSQL
psql -h <pg-host> -U <user> -c "SELECT count(*) FROM pg_stat_activity;"
```

---

## Rollback Procedures

### Code Rollback
```bash
# Kubernetes deployment rollback
kubectl rollout undo deployment/<SERVICE> -n <NAMESPACE>

# Check rollback status
kubectl rollout status deployment/<SERVICE> -n <NAMESPACE>

# View rollout history
kubectl rollout history deployment/<SERVICE> -n <NAMESPACE>
```

### Database Rollback
⚠️ **WARNING:** Coordinate with DBA team
```bash
# Restore from backup (example)
# Follow <DB_RUNBOOK_LINK>
```

### Configuration Rollback
```bash
# Restore previous ConfigMap
kubectl apply -f <PREVIOUS_CONFIG_YAML>

# Or edit and revert
kubectl edit configmap <CONFIG> -n <NAMESPACE>
```

---

## Escalation Contacts

| Role | Name | Slack | Phone | PagerDuty |
|------|------|-------|-------|-----------|
| On-Call Engineer | | `@<handle>` | | `<PD_USER>` |
| SRE Lead | | `@<handle>` | | `<PD_USER>` |
| Tech Lead | | `@<handle>` | | `<PD_USER>` |
| Engineering Manager | | `@<handle>` | | `<PD_USER>` |
| Product Owner | | `@<handle>` | | |

**External Dependencies:**
| Service | On-Call | Escalation Path |
|---------|---------|-----------------|
| `<DEP_SERVICE_1>` | | `<CONTACT>` |
| `<DEP_SERVICE_2>` | | `<CONTACT>` |
| Cloud Provider | | `<CLOUD_SUPPORT>` |

---

## Post-Incident Activities

### Immediate (Within 1 hour)
- [ ] Incident closed in tracking system
- [ ] Summary posted to #<INCIDENT_CHANNEL>
- [ ] Customer communication sent (if external impact)

### Short-term (Within 24 hours)
- [ ] Post-mortem scheduled (SEV-0/1)
- [ ] Initial timeline documented
- [ ] Action items identified

### Long-term (Within 1 week)
- [ ] Post-mortem completed
- [ ] Action items assigned
- [ ] Runbook updated if needed
- [ ] SLOs reviewed for accuracy

---

## Incident Template

```markdown
## Incident: <INCIDENT_ID> - <BRIEF_TITLE>

**Severity:** SEV-<0-3>  
**Start Time:** <TIMESTAMP>  
**End Time:** <TIMESTAMP>  
**Duration:** <DURATION>  
**On-Call Engineer:** <NAME>

### Summary
<Brief description of what happened>

### Impact
- Users affected: <COUNT/percentage>
- Services affected: <LIST>
- Error rate peak: <PERCENTAGE>
- Latency peak: <DURATION>

### Timeline
| Time | Event |
|------|-------|
| <TIME> | <EVENT> |
| <TIME> | <EVENT> |

### Root Cause
<Detailed explanation>

### Resolution
<Steps taken to resolve>

### Action Items
| # | Action | Owner | Due Date |
|---|--------|-------|----------|
| 1 | | | |

### Lessons Learned
<What went well, what could be improved>
```

---

**Template Version:** 1.0  
**Maintained by:** SRE Team  
**Review Cycle:** Quarterly
