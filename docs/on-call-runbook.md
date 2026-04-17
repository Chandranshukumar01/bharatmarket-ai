# On-Call Runbook – BharatMarket AI

**Version**: 1.0  
**Last Updated**: 2026-04-05  
**Scope**: Chaos test failures, scaling events, and production incidents  

---

## Quick Reference Card

| Alert Type | Severity | First Response Time | Escalate After |
|------------|----------|---------------------|----------------|
| Chaos Test Failure | P2 | 2 hours (Monday morning) | 4 hours |
| HPA Scaling Issue | P1 | 15 minutes | 30 minutes |
| Debug Endpoint Exposure | P0 | Immediate | 10 minutes |
| DPDPA Compliance Failure | P0 | 30 minutes | 1 hour |
| Pod CrashLoop | P1 | 10 minutes | 20 minutes |
| High Latency (>500ms p95) | P1 | 20 minutes | 40 minutes |

---

## 1. Alerts & Monitoring

### Dashboards

| Tool | URL | Purpose |
|------|-----|---------|
| Grafana | `https://grafana.bharatmarket.ai/d/bharatmarket` | Real-time metrics, latency, error rates |
| Prometheus | `https://prometheus.bharatmarket.ai` | Raw metrics query, alert rules |
| Kibana (Logs) | `https://logs.bharatmarket.ai` | Application logs, error traces |

### Critical Alerts

#### HighErrorRate
- **Trigger**: Error rate > 0.1% for 5 minutes
- **PromQL**: `rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.001`
- **Action**: Check logs for recent deployments; verify circuit breaker status

#### HighLatency
- **Trigger**: p95 latency > 500ms for 10 minutes
- **PromQL**: `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[10m])) > 0.5`
- **Action**: Check database connection pool; verify cache hit rate

#### PodCrashLoop
- **Trigger**: Pod restarted > 3 times in 10 minutes
- **Kubectl**: `kubectl get pods -n production | grep CrashLoopBackOff`
- **Action**: Check pod logs; verify resource limits; check for OOM

#### HPAFailedToScale
- **Trigger**: HPA unable to scale for 15 minutes
- **Kubectl**: `kubectl describe hpa bharatmarket-api -n production`
- **Action**: Check metrics server; verify CPU/memory metrics available

---

## 2. Chaos Test Failure Playbook

### 2.1 Overview

Chaos tests run every **Sunday at 2:00 AM UTC** via GitHub Actions. Failures indicate real system weaknesses that could cause production incidents.

### 2.2 Inspecting Chaos Test Results

1. **Navigate to GitHub Actions**:
   ```
   https://github.com/Chandranshukumar01/bharatmarket-ai/actions/workflows/chaos.yml
   ```

2. **Find the failed run** (look for red ❌ on Sunday morning runs)

3. **Download artifacts**:
   - Click on the failed run
   - Scroll to "Artifacts" section
   - Download `chaos-report.html` for visual report
   - Download `chaos-junit.xml` for test details

4. **View detailed logs**:
   ```bash
   # Expand the "Run chaos tests" step in GitHub Actions UI
   # Look for test failure messages and stack traces
   ```

### 2.3 Common Failure Patterns

#### Database Connection Pool Exhaustion

**Symptoms**: 
- Test fails with `asyncpg.exceptions.TooManyConnectionsError`
- Error: `FATAL: sorry, too many clients already`

**Diagnosis**:
```bash
# Check current connections
kubectl exec -n production deploy/postgres -- psql -U bharatmarket -c "SELECT count(*) FROM pg_stat_activity;"

# Check connection limit
kubectl exec -n production deploy/postgres -- psql -U bharatmarket -c "SHOW max_connections;"
```

**Resolution**:
1. Immediate: Restart API pods to release connections
   ```bash
   kubectl rollout restart deployment/bharatmarket-api -n production
   ```

2. Short-term: Increase pool size in code (if safe) or add PgBouncer
   ```python
   # backend/core/db/session.py
   # Increase pool_size from 10 to 20
   ```

3. Long-term: Deploy PgBouncer for connection pooling

#### Redis Timeout

**Symptoms**:
- Test fails with `redis.exceptions.TimeoutError`
- High Redis latency in metrics

**Diagnosis**:
```bash
# Check Redis memory usage
kubectl exec -n production deploy/redis -- redis-cli INFO memory | grep used_memory_human

# Check eviction policy
kubectl exec -n production deploy/redis -- redis-cli CONFIG GET maxmemory-policy
```

**Resolution**:
1. Check if Redis is at memory limit:
   ```bash
   kubectl top pod -n production -l app=redis
   ```

2. If memory pressure, increase limit or evict old keys:
   ```bash
   kubectl exec -n production deploy/redis -- redis-cli EVAL "return redis.call('del', unpack(redis.call('keys', 'cache:*')))" 0
   ```

3. Verify eviction policy is `allkeys-lru`:
   ```bash
   kubectl exec -n production deploy/redis -- redis-cli CONFIG SET maxmemory-policy allkeys-lru
   ```

#### Latency Injection Causing Timeouts

**Symptoms**:
- Test fails with timeout errors
- `asyncio.TimeoutError` or `httpx.ReadTimeout`

**Diagnosis**:
- Check timeout settings in failing test
- Review circuit breaker configuration

**Resolution**:
1. Review timeout settings in code:
   ```python
   # backend/utils/circuit_breaker.py
   # Default: recovery_timeout=30.0
   # Consider increasing for external APIs
   ```

2. Check if timeout is appropriate for the operation:
   - DB queries: 5-10 seconds
   - Redis operations: 1-2 seconds
   - External API calls: 30-60 seconds

3. Verify circuit breaker is configured correctly:
   ```python
   # Increase failure threshold if needed
   CircuitBreaker(failure_threshold=5, recovery_timeout=60.0)
   ```

### 2.4 Local Reproduction

To reproduce chaos test failures locally:

```bash
# 1. Navigate to project root
cd "E:\MBA CSE project\bharatmarket-ai"

# 2. Start chaos test environment
docker-compose -f tests/chaos/docker-compose.chaos.yml up -d

# 3. Wait for services to be healthy
sleep 30
curl http://localhost:8001/health/ready

# 4. Run specific failing test
pytest tests/chaos/test_failure_injection.py::TestDatabaseFailure::test_database_failure_recovery -v -s

# 5. Or run all chaos tests
pytest tests/chaos/ -v --timeout=120

# 6. Clean up
docker-compose -f tests/chaos/docker-compose.chaos.yml down
```

### 2.5 Disabling Flaky Tests

If a chaos test is consistently flaky and blocking the pipeline:

1. **Add skip marker** (with Jira ticket reference):
   ```python
   @pytest.mark.skip(reason="CHAOS-123: Flaky due to race condition, investigating")
   def test_unstable_feature():
       ...
   ```

2. **Document in skipped tests file**:
   Add entry to `docs/SKIPPED_TESTS.md` with:
   - Test name and location
   - Reason for skip
   - Jira ticket number
   - Plan to fix

3. **Create Jira ticket** with:
   - Priority: High
   - Component: Chaos Testing
   - Labels: `flaky-test`, `chaos`, `technical-debt`

---

## 3. Scaling Incident Response

### 3.1 Quick Diagnosis

```bash
# Check current pod status
kubectl get pods -n production -l app=bharatmarket-api

# Expected: 2-20 pods, all Running, 0/1 CrashLoopBackOff

# Check HPA status
kubectl get hpa bharatmarket-api -n production

# Expected: TARGETS around 40-60%, REPLICAS within min/max bounds
```

### 3.2 HPA Failure Scenarios

#### Scenario 1: HPA Not Scaling Up

**Symptoms**:
- High CPU/memory usage
- HPA shows CURRENT < TARGET
- Pods not increasing

**Diagnosis**:
```bash
# Check HPA events
kubectl describe hpa bharatmarket-api -n production

# Verify metrics server is running
kubectl top pods -n production -l app=bharatmarket-api

# If metrics unavailable, check metrics-server
kubectl get pods -n kube-system | grep metrics-server
```

**Resolution**:
1. If metrics server down:
   ```bash
   kubectl apply -f k8s/monitoring/metrics-server.yaml
   ```

2. If HPA stuck, manual scale as temporary fix:
   ```bash
   kubectl scale deployment bharatmarket-api --replicas=10 -n production
   ```

3. File incident report and investigate root cause

#### Scenario 2: Pods Crash Due to OOM

**Symptoms**:
- Pods in `CrashLoopBackOff` state
- Previous container terminated with `Reason: OOMKilled`

**Diagnosis**:
```bash
# Check pod status
kubectl describe pod -n production -l app=bharatmarket-api

# Look for:
# Last State: Terminated
# Reason: OOMKilled
# Exit Code: 137
```

**Resolution**:
1. Immediate: Increase memory limits
   ```bash
   # Edit k8s/deployment.yaml
   # Change:
   #   limits:
   #     memory: "2Gi"   # Increase from 1Gi to 2Gi
   ```

2. Apply changes:
   ```bash
   kubectl apply -f k8s/deployment.yaml -n production
   kubectl rollout status deployment/bharatmarket-api -n production
   ```

3. Verify:
   ```bash
   kubectl get pods -n production -l app=bharatmarket-api
   # Should show Running state
   ```

#### Scenario 3: Scale-Up Too Slow

**Symptoms**:
- Traffic spike causing 503 errors
- HPA taking >5 minutes to add pods

**Immediate Fix**:
```bash
# Emergency manual scale
kubectl scale deployment bharatmarket-api --replicas=15 -n production

# Verify
kubectl get pods -n production -l app=bharatmarket-api --watch
```

**Long-term Fix**:
- Reduce HPA stabilization window
- Pre-scale before known traffic spikes (festivals)
- Consider cluster autoscaler for node-level scaling

---

## 4. Security Incident (Debug Endpoints Reappear)

### 4.1 Detection

**Alert**: Security scan or manual check finds debug endpoints accessible:
```bash
curl -v https://api.bharatmarket.ai/debug/echo
# Should return 404, but returns 200 with data
```

**Impact**: CVSS 9.1 - Information disclosure, potential remote code execution

### 4.2 Immediate Response (First 10 minutes)

1. **Restart all API pods** (immediate containment):
   ```bash
   kubectl rollout restart deployment/bharatmarket-api -n production
   kubectl rollout status deployment/bharatmarket-api -n production
   ```

2. **Verify endpoints are 404**:
   ```bash
   curl -v https://api.bharatmarket.ai/debug/echo
   # Expected: HTTP/2 404
   
   curl -v https://api.bharatmarket.ai/debug/db-ping
   # Expected: HTTP/2 404
   
   curl -v https://api.bharatmarket.ai/debug/pprof/heap
   # Expected: HTTP/2 404
   ```

3. **Verify /metrics still works** (should be protected):
   ```bash
   curl -v https://api.bharatmarket.ai/metrics
   # Expected: HTTP/2 401 (no token)
   
   curl -H "Authorization: Bearer $METRICS_TOKEN" https://api.bharatmarket.ai/metrics
   # Expected: HTTP/2 200 with metrics
   ```

### 4.3 Root Cause Investigation

1. **Check recent deployments**:
   ```bash
   kubectl rollout history deployment/bharatmarket-api -n production
   # Look for unexpected or unauthorized deployments
   ```

2. **Review git history** for main branch:
   ```bash
   git log --oneline -20
   # Look for commits related to debug routes, middleware, or auth
   ```

3. **Check if Clerk public_paths was modified**:
   ```bash
   git diff HEAD~5 backend/api/main.py | grep -A5 -B5 "public_paths"
   ```

### 4.4 Permanent Fix

1. **If commit re-exposed debug routes**:
   ```bash
   # Revert the commit
   git revert <commit-hash>
   git push origin main
   
   # Or create fix commit
   git checkout -b hotfix/remove-debug-routes
   # Edit backend/api/main.py to remove debug paths from public_paths
   git commit -m "SECURITY: Remove debug routes from public access"
   git push origin hotfix/remove-debug-routes
   # Create PR and merge immediately
   ```

2. **Verify via architecture test**:
   ```bash
   ENVIRONMENT=production pytest tests/architecture/test_debug_routes_security.py -v
   # All tests should pass
   ```

3. **Update runbook** with lessons learned

### 4.5 Post-Incident

1. **File security incident report** within 24 hours
2. **Notify security team** via Slack
3. **Review access controls** - who can deploy to production?
4. **Consider additional monitoring** for debug endpoint exposure

---

## 5. DPDPA Compliance Failure

### 5.1 Overview

The Digital Personal Data Protection Act (DPDPA) 2023 requires:
- Consent management for data processing
- Data Subject Access Requests (DSAR) fulfillment within 30 days
- Grievance mechanism with 30-day resolution SLA

### 5.2 Consent API Failure

#### Check Consent Endpoint

```bash
# Get JWT token for test user
export JWT=$(clerk token --user-id test-user)

# Test consent endpoint
curl -H "Authorization: Bearer $JWT" \
  https://api.bharatmarket.ai/api/v1/privacy/consent

# Expected: 200 OK with consent preferences
```

#### Common Failures

**Symptom**: 401 Unauthorized
- **Check**: JWT token validity and expiration
- **Fix**: Regenerate token if expired

**Symptom**: 500 Internal Server Error
- **Check**: Database connection
- **Diagnosis**:
  ```bash
  kubectl logs -n production -l app=bharatmarket-api | grep -i consent
  ```
- **Fix**: Verify `consent_records` table exists and has proper indexes

**Symptom**: Empty response or null fields
- **Check**: User has consent record in database
- **Diagnosis**:
  ```sql
  SELECT * FROM consent_records WHERE user_id = 'test-user';
  ```
- **Fix**: Create default consent record for user

### 5.3 Grievances Not Showing

#### Database Check

```sql
-- Check grievance_tickets table
SELECT COUNT(*) FROM grievance_tickets WHERE status = 'OPEN';

-- Check recent tickets
SELECT * FROM grievance_tickets 
WHERE created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC;
```

#### API Check

```bash
# List grievances
curl -H "Authorization: Bearer $JWT" \
  https://api.bharatmarket.ai/api/v1/privacy/grievance

# Expected: Array of grievance objects with status
```

#### Resolution

1. **If table missing**:
   ```bash
   # Run migrations
   alembic upgrade head
   ```

2. **If API returns 500**:
   - Check logs for SQL errors
   - Verify RLS policies are correct
   ```sql
   -- Check RLS policies
   SELECT * FROM pg_policies WHERE tablename = 'grievance_tickets';
   ```

3. **If data exists but not showing**:
   - Check if user_id filter is working correctly
   - Verify JWT contains correct user ID

### 5.4 DSAR (Data Subject Access Request) Not Fulfilled

**Critical**: 30-day SLA violation carries INR 250 crore penalty risk.

#### Check DSAR Status

```sql
-- Find overdue DSARs
SELECT request_id, created_at, status, 
       created_at + INTERVAL '30 days' as deadline
FROM dsar_requests
WHERE status != 'COMPLETED'
  AND created_at + INTERVAL '30 days' < NOW();
```

#### Escalation Path

If any DSAR is approaching 30-day deadline without completion:

1. **Immediate (within 1 hour)**:
   - Notify legal team via Slack @legal-team
   - Create high-priority Jira ticket: `DPDPA-DSAR-<request_id>`

2. **Manual fulfillment**:
   ```bash
   # Generate data export
   python scripts/generate-dsar-export.py --user-id <user_id> --output dsar-export.zip
   
   # Upload to secure storage
   aws s3 cp dsar-export.zip s3://bharatmarket-dsar-exports/
   
   # Mark as completed
   curl -X PATCH \
     -H "Authorization: Bearer $ADMIN_TOKEN" \
     -d '{"status": "COMPLETED", "download_url": "s3://..."}' \
     https://api.bharatmarket.ai/api/v1/privacy/dsar/<request_id>
   ```

3. **Document**:
   - Reason for delay
   - Actions taken
   - Confirmation of data delivery to user

### 5.5 Compliance Monitoring

**Daily Checks**:
- Number of pending grievances > 7 days old: Should be 0
- Number of pending DSARs > 25 days: Should be 0

**Queries**:
```sql
-- Stale grievances
SELECT COUNT(*) FROM grievance_tickets 
WHERE status = 'OPEN' 
  AND created_at < NOW() - INTERVAL '7 days';

-- Approaching DSAR deadline
SELECT COUNT(*) FROM dsar_requests
WHERE status != 'COMPLETED'
  AND created_at + INTERVAL '25 days' < NOW();
```

---

## 6. Contact Escalation

### 6.1 Escalation Matrix

| Severity | On-Call Engineer | Dev Lead | SRE Lead | Security Lead | Executive |
|----------|------------------|----------|----------|---------------|-----------|
| P3 (Low) | 4 hours | 8 hours | 24 hours | N/A | N/A |
| P2 (Medium) | 2 hours | 4 hours | 8 hours | 24 hours | N/A |
| P1 (High) | 30 min | 1 hour | 2 hours | 4 hours | 24 hours |
| P0 (Critical) | 15 min | 30 min | 1 hour | 2 hours | 4 hours |

### 6.2 Contacts

**TODO: Replace placeholder contacts with actual information**

| Role | Slack | Email | Phone | Backup |
|------|-------|-------|-------|--------|
| Dev Lead | @dev-lead | dev-lead@bharatmarket.ai | +91-XXXX-XXXXXX | @dev-lead-backup |
| SRE On-Call | @sre-oncall | sre-oncall@bharatmarket.ai | +91-XXXX-XXXXXX | @sre-backup |
| Security Lead | @security-lead | security@bharatmarket.ai | +91-XXXX-XXXXXX | @security-backup |
| Engineering Manager | @eng-manager | eng-manager@bharatmarket.ai | +91-XXXX-XXXXXX | @eng-manager-backup |
| Legal (DPDPA) | @legal-team | legal@bharatmarket.ai | +91-XXXX-XXXXXX | N/A |

### 6.3 Escalation Templates

**Slack - Initial Alert**:
```
🚨 [P1] HighErrorRate on bharatmarket-api
- Error rate: 5.2% (threshold: 0.1%)
- Duration: 10 minutes
- First responder: @oncall-engineer
- Runbook: docs/on-call-runbook.md#HighErrorRate
```

**Slack - Escalation**:
```
⬆️ [P1] Escalating HighErrorRate to @dev-lead
- Issue persisting > 1 hour
- Initial attempts: Restarted pods, checked logs
- Need help with: Database connection investigation
- Join: #incident-response-2026-04-05
```

---

## Appendix A: Runbook Maintenance

### Quarterly Review

- [ ] Verify all commands still work
- [ ] Update contact information
- [ ] Add new failure patterns from recent incidents
- [ ] Remove obsolete sections
- [ ] Test all links and dashboards

### After Each Incident

- [ ] Document new failure patterns
- [ ] Update resolution steps if process changed
- [ ] Add lessons learned
- [ ] Share learnings with team

---

## Appendix B: Useful Commands Reference

```bash
# Get pod logs
kubectl logs -n production -l app=bharatmarket-api --tail=100

# Follow logs
kubectl logs -n production -l app=bharatmarket-api -f

# Previous container logs (if crashed)
kubectl logs -n production -l app=bharatmarket-api --previous

# Describe pod for events
kubectl describe pod -n production <pod-name>

# Check resource usage
kubectl top pods -n production

# Check events
kubectl get events -n production --sort-by=.lastTimestamp

# Rollout status
kubectl rollout status deployment/bharatmarket-api -n production

# Rollback deployment
kubectl rollout undo deployment/bharatmarket-api -n production

# Port forward for local debugging
kubectl port-forward -n production svc/bharatmarket-api 8080:8000

# Exec into pod
kubectl exec -it -n production deploy/bharatmarket-api -- /bin/sh

# Check environment variables
kubectl exec -it -n production deploy/bharatmarket-api -- env | grep -i debug

# Test health endpoint
curl http://localhost:8080/health/ready
```

---

## Appendix C: Chaos Test Schedule

**Automated Runs**:
- Weekly: Sunday 2:00 AM UTC
- Trigger: GitHub Actions cron
- Notification: #chaos-tests Slack channel

**Manual Triggers**:
- Pre-release: Run full suite before major releases
- Post-incident: Run to verify fix resilience
- On-demand: Via GitHub Actions "Run workflow" button

---

**END OF RUNBOOK**

*This document is a living guide. Update it after each incident to capture new learnings.*

---

## Appendix D: Monthly Secrets Rotation

### D.1 Overview

Security best practice requires rotating secrets every 30 days. This section covers rotation of the `METRICS_SECRET_TOKEN` used for `/metrics` endpoint authentication.

**Rotation Schedule**: First Monday of each month  
**Impact**: Brief Prometheus scrape gap (30-60 seconds if using restart, zero if using reload)  
**Rollback**: Keep old token valid for 5 minutes during transition (optional)

---

### D.2 Pre-Rotation Checklist

- [ ] Schedule maintenance window (low traffic period recommended)
- [ ] Notify team via #ops channel
- [ ] Verify Prometheus targets page accessible
- [ ] Ensure kubectl/render CLI access available
- [ ] Generate new token (see Step 1 below)

---

### D.3 Step-by-Step Rotation

#### Step 1: Generate New Secure Token

**PowerShell (Windows)**:
```powershell
$newToken = [System.Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Minimum 0 -Maximum 256 } | ForEach-Object { [byte]$_ }))
Write-Output "NEW_TOKEN: $newToken"
```

**Linux/Mac**:
```bash
NEW_TOKEN=$(openssl rand -base64 32)
echo "NEW_TOKEN: $NEW_TOKEN"
```

**Save the token** - you'll need it for the next steps.

---

#### Step 2A: Update Backend (Render)

If deploying on Render:

1. Go to Render Dashboard → Your Service → Environment
2. Update `METRICS_SECRET_TOKEN` with the new token
3. Save changes (auto-deploys)
4. Wait for deployment to complete (usually 1-2 minutes)

**Verify backend updated**:
```bash
curl -H "Authorization: Bearer <NEW_TOKEN>" https://your-domain/metrics
# Expected: 200 with metrics data
```

---

#### Step 2B: Update Backend (Kubernetes)

If deploying on Kubernetes:

**Option 1: Edit secret directly**
```bash
# Get current secret (optional, for backup)
kubectl get secret metrics-token -n monitoring -o jsonpath='{.data.token}' | base64 -d

# Create new secret
kubectl create secret generic metrics-token \
  --from-literal=token=<NEW_TOKEN> \
  --dry-run=client -o yaml | kubectl apply -f -
```

**Option 2: Use kubectl patch**
```bash
# Encode new token to base64
NEW_TOKEN_B64=$(echo -n '<NEW_TOKEN>' | base64)

# Patch the secret
kubectl patch secret metrics-token -n monitoring \
  --type='json' -p='[{"op": "replace", "path": "/data/token", "value":"'$NEW_TOKEN_B64'"}]'
```

**Restart backend pods to pick up new env var**:
```bash
# Only needed if METRICS_SECRET_TOKEN is passed as env var
kubectl rollout restart deployment/bharatmarket-api -n production
kubectl rollout status deployment/bharatmarket-api -n production
```

---

#### Step 3: Reload Prometheus

Prometheus reads the token from a mounted file (`bearer_token_file`). It does NOT auto-reload when the secret changes.

**Option A: Graceful reload (preferred)**
```bash
# Send SIGHUP to reload config without restart
kubectl exec -it deployment/prometheus -n monitoring -- kill -HUP 1

# Or use Prometheus management API if enabled
curl -X POST http://prometheus:9090/-/reload
```

**Option B: Pod restart (causes 30-60s scrape gap)**
```bash
kubectl rollout restart deployment/prometheus -n monitoring
kubectl rollout status deployment/prometheus -n monitoring
```

---

#### Step 4: Verify Token Works

**Test new token against /metrics**:
```bash
# Should return 200 with metrics
curl -H "Authorization: Bearer <NEW_TOKEN>" https://api.bharatmarket.ai/metrics

# Old token should fail (401)
curl -H "Authorization: Bearer <OLD_TOKEN>" https://api.bharatmarket.ai/metrics
# Expected: HTTP 401 Unauthorized
```

---

#### Step 5: Verify Prometheus Scrape

**Port-forward to Prometheus**:
```bash
kubectl port-forward svc/prometheus 9090:9090 -n monitoring
```

**Check targets page**:
1. Open http://localhost:9090/targets
2. Find `bharatmarket-ai-api` job
3. Verify:
   - Status: **UP**
   - Last scrape: Within last 15s
   - Error: None (no "401 Unauthorized")

**Alternative: Check via Prometheus API**:
```bash
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | select(.labels.job == "bharatmarket-ai-api")'

# Should show:
# {
#   "health": "up",
#   "lastError": "",
#   "lastScrape": "2024-...",
#   "lastScrapeDuration": 0.123,
#   "state": "up"
# }
```

---

#### Step 6: Clean Up

- [ ] Revoke old token from all locations
- [ ] Delete old token from password manager/1Password
- [ ] Update team password vault with new token
- [ ] Close any rotation-related Jira tickets

---

### D.4 Rollback Procedure

If rotation fails:

1. **Revert to old token**:
   ```bash
   # Restore previous secret version
   kubectl rollout undo secret/metrics-token -n monitoring
   
   # Or re-apply old token manually
   kubectl create secret generic metrics-token \
     --from-literal=token=<OLD_TOKEN> \
     --dry-run=client -o yaml | kubectl apply -f -
   ```

2. **Restart Prometheus** to pick up old token:
   ```bash
   kubectl rollout restart deployment/prometheus -n monitoring
   ```

3. **Verify targets are UP** (see Step 5)

4. **Investigate failure** before re-attempting rotation

---

### D.5 Automation Script

**Save as `scripts/rotate-metrics-token.ps1`**:

```powershell
<#
.SYNOPSIS
    Rotates METRICS_SECRET_TOKEN for /metrics authentication.
.DESCRIPTION
    Generates new token, updates K8s secret, reloads Prometheus, verifies success.
.NOTES
    Requires: kubectl configured for cluster, port-forward access to Prometheus
#>

param(
    [string]$Namespace = "monitoring",
    [string]$PrometheusDeployment = "prometheus",
    [string]$BackendDeployment = "bharatmarket-api",
    [switch]$SkipBackendRestart,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

Write-Host "🔑 METRICS_SECRET_TOKEN Rotation Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# Step 1: Generate new token
Write-Host "`n[1/6] Generating new secure token..." -ForegroundColor Yellow
$newToken = [System.Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Minimum 0 -Maximum 256 } | ForEach-Object { [byte]$_ }))
Write-Host "    New token generated (length: $($newToken.Length))"

if ($DryRun) {
    Write-Host "`n🔍 DRY RUN MODE - No changes will be made" -ForegroundColor Magenta
    Write-Host "    Token: $newToken"
    exit 0
}

# Step 2: Get old token (for verification)
Write-Host "`n[2/6] Retrieving current token..." -ForegroundColor Yellow
$oldToken = kubectl get secret metrics-token -n $Namespace -o jsonpath='{.data.token}' 2>$null | base64 -d
if ($oldToken) {
    Write-Host "    Current token found (length: $($oldToken.Length))"
} else {
    Write-Host "    ⚠️  No existing token found - this may be first rotation" -ForegroundColor Yellow
}

# Step 3: Update K8s secret
Write-Host "`n[3/6] Updating Kubernetes secret..." -ForegroundColor Yellow
$newTokenB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($newToken))
$patchJson = "[{`"op`": `"replace`", `"path`": `"/data/token`", `"value`": `"$newTokenB64`"}]"
kubectl patch secret metrics-token -n $Namespace --type='json' -p=$patchJson | Out-Null
Write-Host "    ✅ Secret updated"

# Step 4: Restart backend (if needed)
if (-not $SkipBackendRestart) {
    Write-Host "`n[4/6] Restarting backend to pick up new env var..." -ForegroundColor Yellow
    kubectl rollout restart deployment/$BackendDeployment -n production | Out-Null
    kubectl rollout status deployment/$BackendDeployment -n production --timeout=120s | Out-Null
    Write-Host "    ✅ Backend restarted"
} else {
    Write-Host "`n[4/6] Skipping backend restart (use current running config)"
}

# Step 5: Reload Prometheus
Write-Host "`n[5/6] Reloading Prometheus configuration..." -ForegroundColor Yellow
try {
    # Try graceful reload first
    kubectl exec -it deployment/$PrometheusDeployment -n $Namespace -- kill -HUP 1 2>$null
    Write-Host "    ✅ Prometheus reloaded (SIGHUP)"
} catch {
    # Fall back to restart
    Write-Host "    ⚠️  Graceful reload failed, restarting pod..." -ForegroundColor Yellow
    kubectl rollout restart deployment/$PrometheusDeployment -n $Namespace | Out-Null
    kubectl rollout status deployment/$PrometheusDeployment -n $Namespace --timeout=120s | Out-Null
    Write-Host "    ✅ Prometheus restarted"
}

# Step 6: Verify
Write-Host "`n[6/6] Verifying rotation..." -ForegroundColor Yellow

# Check /metrics with new token
$testUrl = "https://api.bharatmarket.ai/metrics"
try {
    $response = Invoke-RestMethod -Uri $testUrl -Headers @{ "Authorization" = "Bearer $newToken" } -ErrorAction Stop
    Write-Host "    ✅ New token works (HTTP 200)"
} catch {
    Write-Host "    ❌ New token failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Check old token fails (optional)
if ($oldToken) {
    try {
        Invoke-RestMethod -Uri $testUrl -Headers @{ "Authorization" = "Bearer $oldToken" } -ErrorAction Stop | Out-Null
        Write-Host "    ⚠️  Old token still works - may need backend restart" -ForegroundColor Yellow
    } catch {
        if ($_.Exception.Response.StatusCode -eq 401) {
            Write-Host "    ✅ Old token rejected (HTTP 401)"
        }
    }
}

Write-Host "`n✅ Rotation complete!" -ForegroundColor Green
Write-Host "   New token: $newToken"
Write-Host "`n📋 Next steps:"
Write-Host "   1. Update team password vault"
Write-Host "   2. Verify Prometheus targets at http://prometheus:9090/targets"
Write-Host "   3. Document rotation in #ops channel"
```

**Usage**:
```powershell
# Dry run (no changes)
.\scripts\rotate-metrics-token.ps1 -DryRun

# Full rotation
.\scripts\rotate-metrics-token.ps1

# Skip backend restart (if token not passed as env var)
.\scripts\rotate-metrics-token.ps1 -SkipBackendRestart
```

---

### D.6 Post-Rotation Checklist

- [ ] New token stored in team password manager (1Password/Bitwarden)
- [ ] Old token removed from all locations
- [ ] Prometheus targets show UP status
- [ ] No alerts triggered during rotation
- [ ] Team notified in #ops channel
- [ ] Jira ticket closed (if applicable)
- [ ] Next rotation scheduled (30 days from now)

---

### D.7 Troubleshooting

#### Issue: Prometheus still shows 401 errors after rotation

**Cause**: Prometheus didn't reload the new token  
**Fix**:
```bash
# Force reload
kubectl exec -it deployment/prometheus -n monitoring -- kill -HUP 1

# Verify file updated
kubectl exec -it deployment/prometheus -n monitoring -- cat /etc/prometheus/secrets/metrics-token/token
```

#### Issue: Backend rejects new token

**Cause**: Backend not restarted or env var not updated  
**Fix**:
```bash
# Check env var in pod
kubectl exec -it deployment/bharatmarket-api -n production -- env | grep METRICS

# Restart if needed
kubectl rollout restart deployment/bharatmarket-api -n production
```

#### Issue: Rotation partially failed (Prometheus UP but old token still works)

**Cause**: Backend has both tokens cached or config issue  
**Fix**: Follow Rollback Procedure (Section D.4), then investigate root cause before re-attempting.

---

*Last rotation: ___ (fill in date)*  
*Next scheduled rotation: ___ (30 days from last rotation)*
