# Production Runbook

## 📊 Monitoring & Observability

### Health Checks
- **Endpoint**: `https://bharatmarket-api.onrender.com/health`
- **Expected Response**: `{"status": "healthy", ...}`
- **Frequency**: Every 1-5 minutes (UptimeRobot/Pingdom)

### Grafana Dashboard
- **Location**: `/monitoring/grafana_dashboard.json`
- **Import**: Import this JSON into your Grafana instance.
- **Key Panels**:
  - Request Rate (Req/s)
  - Latency (p95)
  - Error Rate (%)
  - Active Users

### Key Metrics (Prometheus)
| Metric | Query | Alert Threshold |
|--------|-------|-----------------|
| **Request Rate** | `rate(http_requests_total[5m])` | > 100 req/s (DDOS?) |
| **Error Rate** | `rate(http_requests_total{status=~"5.."}[5m])` | > 1% |
| **Latency** | `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))` | > 2s |

## 🔔 Alerting Configuration

### Critical Alerts (PagerDuty/Email)
- **High Error Rate**: > 5% of requests failing for 5m
- **High Latency**: p95 > 5s for 5m
- **Replica Down**: `up == 0` for any service

### Warning Alerts (Slack/Email)
- **Disk Space**: Usage > 85%
- **Memory**: Usage > 85%

## 📜 Logging

### Render Logs
- Access via Render Dashboard > Logs
- Logs are structured JSON (where possible)
- Look for `level="error"` or `exc_info`

### Common Log Patterns
- `ConnectionRefusedError`: Database/Redis down.
- `PermissionsError`: Check file system permissions (rare in container).
- `ClerkAuthenticationError`: Check CLERK_SECRET_KEY.

## 🐛 Troubleshooting

### 1. Database Connection Failed
- **Symptom**: `/health` returns `postgres: error`.
- **Check**: Supabase dashboard for outage.
- **Action**: Check `DATABASE_URL` env var. Restart service.

### 2. CORS Errors
- **Symptom**: Frontend calls fail with CORS.
- **Action**: Verify `CORS_ORIGINS` in Render env vars includes `https://bharatmarket-ai.vercel.app`.

### 3. Cold Starts
- **Symptom**: First request takes 10-20s.
- **Action**: Upgrade to paid Render instance or use uptime monitor to keep awake.

## 🔄 Routine Maintenance

- **Database Backups**: Supabase handles auto-backups (Pro tier allows PITR).
- **Token Rotation**: Rotate `API_KEY` and Service Tokens quarterly.
- **Dependency Updates**: Run `pip install -U -r requirements.txt` and test monthly.

---

## 🚨 Pager Playbook: Alert Response Procedures

Real alerts you'll encounter on Render free tier. Response time target: **acknowledge within 5 minutes, resolve within 30 minutes**.

### Alert: High Error Rate (>5% 5xx errors for 5m)

**Severity:** P1 (Page immediately)  
**Notification:** PagerDuty/Email/SMS

**Response Steps:**

1. **Acknowledge** (2 min)
   - PagerDuty: Click "Acknowledge"
   - Slack: Post in #incidents: "Investigating high error rate"

2. **Assess** (3 min)
   ```bash
   # Check health endpoint
   curl https://bharatmarket-api.onrender.com/health
   
   # Check Render dashboard for outages
   open https://dashboard.render.com/
   
   # Check recent deployments
   git log --oneline -5
   ```

3. **Mitigate** (10 min)
   - **If recent deployment caused:**
     ```bash
     git revert HEAD
     git push origin main
     ```
   - **If database connection issue:**
     - Check Supabase status: https://status.supabase.com/
     - Verify `DATABASE_URL` in Render environment variables
     - Restart service via Render dashboard
   - **If memory exhaustion:**
     - Restart container via Render dashboard
     - Check `logs.render.com` for memory errors
   - **If quota exhaustion (Gemini/TimeGPT):**
     - Verify fallback to cached responses is working
     - Check BudgetManager dashboard for quota status

4. **Communicate** (5 min)
   - Post in #incidents: "Root cause: [X]. Mitigation: [Y]. Monitoring."
   - Update status page if customer-facing outage

5. **Escalation**
   - If not resolved in 30 min → Page secondary on-call
   - If database corruption suspected → Immediate backup restoration

---

### Alert: High Latency (P95 >500ms for 5m)

**Severity:** P2 (Warning, respond within 15 min)  
**Notification:** Slack #alerts

**Response Steps:**

1. **Check Redis** (2 min)
   ```bash
   # Redis connectivity
   redis-cli -u $REDIS_URL ping
   
   # Check cache hit rate
   redis-cli info stats | grep keyspace
   ```
   - If `PONG` fails → Redis outage, restart via Render

2. **Check PostgreSQL** (3 min)
   ```bash
   # Connection pool status
   python scripts/health_check.py --verbose
   
   # Check for slow queries
   # (Query pg_stat_statements if enabled)
   ```

3. **Identify Cache Miss Spike** (5 min)
   - Check if specific endpoint slowed down: `/api/v1/campaigns/generate`
   - If yes → Likely cold cache after deployment
   - Pre-warm cache: `python scripts/warm_cache.py`

4. **Database Index Check** (10 min)
   - Missing index on `campaign_runs.created_at` or `predictions.customer_id`
   - Check `migrations/versions/` for pending indexes
   - Run: `alembic upgrade head`

---

### Alert: Replica Down (up == 0)

**Severity:** P1 (Page immediately)  
**Likely Cause:** Render free tier sleep after 15 min inactivity

**Response Steps:**

1. **Check if cold start** (2 min)
   - First request after inactivity takes 10-20s (expected)
   - Check Render logs for "Starting service..."

2. **Force wake** (1 min)
   ```bash
   curl https://bharatmarket-api.onrender.com/health
   ```
   - Repeat 3 times if needed

3. **If service fails to start** (5 min)
   - Check Render logs for crash: `ModuleNotFoundError`, `ConnectionRefusedError`
   - Check environment variables (CLERK_SECRET_KEY, DATABASE_URL)
   - Redeploy: "Manual Deploy" in Render dashboard

4. **Prevention**
   - Set up UptimeRobot ping every 5 minutes to prevent sleep
   - Or upgrade to paid Render tier ($7/month, no sleep)

---

## 📊 Service Level Agreements (SLA)

Realistic targets for Render free tier deployment.

| Metric | Target | Free Tier Limitation | Measurement |
|--------|--------|---------------------|-------------|
| **Availability** | 99% | Render may sleep after 15 min inactivity | UptimeRobot pings every 5 min |
| **P95 Latency** | <200ms | Cold starts may hit 5s | Prometheus histogram |
| **P99 Latency** | <500ms | Rare cold starts spike | Prometheus histogram |
| **Error Rate** | <1% | Best effort, no SLA guarantee | 5xx / total requests |
| **Cold Start** | <10s | Free tier container spin-up | Health check response time |

### Free Tier Constraints Acknowledged

**Render Free Tier Limitations:**
- **Sleep:** After 15 min inactivity (cold start penalty)
- **No SLA:** Render provides no uptime guarantee
- **Manual Scaling:** No auto-scaling on free tier
- **No Multi-Region:** Single region only (Singapore)

**Impact on SMBs:**
- Acceptable for portfolio/demo use
- Not suitable for 24/7 production with paying customers
- **Upgrade Path:** $7/month Render Starter removes sleep, adds custom domains

---

## 🏥 Disaster Recovery (Phase 2)

> ⚠️ **Current Status:** Limited DR due to free tier constraints
> 
> **RTO (Recovery Time Objective):** Manual recovery within 2 hours  
> **RPO (Recovery Point Objective):** 24 hours (daily SQLite backup to local disk)

### Current Backup Strategy

```bash
# Daily backup (runs via cron on local dev machine)
pg_dump $DATABASE_URL > backups/daily_$(date +%Y%m%d).sql

# Store locally (free tier, no S3)
ls -lh backups/
```

### Phase 2: Production DR (Paid Tier Required)

| Capability | Current (Free) | Future (Paid) |
|-----------|----------------|---------------|
| **Multi-Region** | ❌ Single (Singapore) | ✅ Singapore + Ohio |
| **Auto-Failover** | ❌ Manual DNS update | ✅ Render native |
| **S3 Backups** | ❌ Local disk only | ✅ Automated daily |
| **PITR** | ❌ 24h RPO | ✅ Point-in-time recovery |
| **RTO** | 2 hours manual | 15 min automated |

**When to Implement:**
- First paying customer (>$100 MRR)
- SLA requirement from enterprise pilot
- Funding secured for infrastructure costs

---

## 📞 Escalation Contacts

| Role | Contact | When to Escalate |
|------|---------|------------------|
| **Primary On-Call** | [Your Email/Phone] | All P1/P2 alerts |
| **Secondary On-Call** | [Peer/Backup] | Primary unresponsive 30 min |
| **Database Admin** | [Supabase Support] | Data corruption suspected |
| **Infrastructure** | [Render Support] | Platform-level outage |
| **Security** | [Your Email] | Security incident |

