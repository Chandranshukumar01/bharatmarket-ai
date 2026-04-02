# Disaster Recovery Runbook

## Overview

**Document**: BharatMarket AI Disaster Recovery Procedures  
**Version**: 1.0  
**Last Updated**: 2026-04-01  
**Owner**: SRE Team  
**RPO** (Recovery Point Objective): 24 hours  
**RTO** (Recovery Time Objective): 1 hour  

---

## Emergency Contacts

| Role | Name | Phone | Slack | Escalation |
|------|------|-------|-------|------------|
| **Primary On-Call** | [TBD] | PagerDuty | #incidents | 15 min |
| **SRE Lead** | [TBD] | [TBD] | @sre-lead | 30 min |
| **Engineering Lead** | [TBD] | [TBD] | @eng-lead | 1 hour |
| **CTO** | [TBD] | [TBD] | @cto | 2 hours |

---

## Incident Severity Levels

### P0 - Critical (Complete Outage)
- **Definition**: Production completely unavailable OR data loss/corruption
- **Examples**: Database failure, all pods down, data breach
- **Response Time**: 15 minutes
- **Communication**: Immediate Slack #incidents + Status page update
- **Post-mortem**: Within 24 hours

### P1 - High (Major Degradation)
- **Definition**: Core functionality severely impaired
- **Examples**: > 50% error rate, > 5s latency, partial data unavailability
- **Response Time**: 1 hour
- **Communication**: Slack #incidents
- **Post-mortem**: Within 48 hours

### P2 - Medium (Minor Impact)
- **Definition**: Non-critical features affected
- **Examples**: Single feature broken, performance degradation < 50%
- **Response Time**: 4 hours
- **Communication**: Internal ticket
- **Post-mortem**: Within 1 week

### P3 - Low (Minimal Impact)
- **Definition**: Cosmetic issues or monitoring gaps
- **Examples**: Dashboard glitch, false alert
- **Response Time**: Next business day
- **Communication**: Ticket tracking
- **Post-mortem**: Optional

---

## Scenario 1: Database Failure (PostgreSQL)

### Detection
- `/health/ready` returns 503
- PostgreSQL connection errors in logs
- Alert: `DatabaseConnectionsHigh` or `DatabaseDown`

### Impact
- Cannot read/write campaign data
- Cannot authenticate new users
- Analytics unavailable

### Immediate Actions (First 5 minutes)

1. **Verify failure**:
   ```bash
   curl https://api.bharatmarket.ai/health/ready | jq .
   # Check for: "postgres": "error"
   ```

2. **Check Render Dashboard**:
   - Go to https://dashboard.render.com
   - Check PostgreSQL service status
   - Look for provider outages

3. **Assess scope**:
   - Is it connection limit? (Check active connections)
   - Is it disk space? (Check storage metrics)
   - Is it provider outage?

### Recovery Procedures

#### Option A: Connection Limit Exceeded

```bash
# 1. Kill long-running queries (if accessible)
SELECT pid, state, query_start, query 
FROM pg_stat_activity 
WHERE state = 'active' 
  AND query_start < NOW() - INTERVAL '5 minutes';

-- Terminate long queries
SELECT pg_terminate_backend(pid) 
FROM pg_stat_activity 
WHERE state = 'active' 
  AND query_start < NOW() - INTERVAL '5 minutes';
```

```bash
# 2. Restart backend pods to clear connection pool
kubectl rollout restart deployment/bharatmarket-ai-api
# OR on Render: Manual deploy (restarts containers)
```

#### Option B: Render PostgreSQL Service Down

1. **Check Render Status Page**: https://status.render.com
2. **If Render outage**: Wait for resolution (no action possible)
3. **If isolated issue**: Contact Render support with service ID

#### Option C: Data Corruption

1. **Identify last known good backup**:
   - Render Dashboard → PostgreSQL → Backups
   - Note backup timestamp

2. **Create snapshot of corrupted state** (forensics):
   - Export current data if accessible
   - Save for investigation

3. **Restore from backup**:
   ```
   Render Dashboard → PostgreSQL → Restore
   Select backup timestamp
   Confirm restore (will replace current data)
   ```

4. **Verify restore**:
   ```bash
   curl https://api.bharatmarket.ai/health/ready
   # Should show: "postgres": "ok"
   ```

5. **Replay missing transactions** (if any):
   - Check application logs for queued writes
   - Manual data reconciliation if needed

### Post-Recovery

- [ ] Verify all services healthy
- [ ] Check data consistency (sample queries)
- [ ] Update status page
- [ ] Begin post-mortem

---

## Scenario 2: Cache Failure (Redis)

### Detection
- `/health/ready` shows "redis": "error"
- Application logs: Redis connection errors
- Degraded performance (requests slower)

### Impact
- Cache misses increase latency
- No session storage (if using Redis sessions)
- Rate limiting may fail open

### Recovery

1. **Check Redis status**:
   ```bash
   # Via Render dashboard
   # OR if self-hosted:
   redis-cli ping
   ```

2. **Restart Redis** (if self-hosted):
   ```bash
   docker-compose restart redis
   # OR
   kubectl rollout restart statefulset/redis
   ```

3. **Verify fallback working**:
   - Application should use SQLite L3 cache
   - Check logs for: "Redis not available, using SQLite fallback"

4. **Clear corrupted cache** (if data corruption suspected):
   ```bash
   redis-cli FLUSHDB
   ```

### Post-Recovery

- [ ] Verify Redis connection
- [ ] Monitor cache hit rate recovery
- [ ] Check no data inconsistency

---

## Scenario 3: Complete Region Failure

### Detection
- All health checks failing from multiple locations
- Render/Vercel status page shows regional outage
- DNS resolution issues

### Impact
- Complete service unavailability
- No disaster recovery region currently implemented

### Recovery (Manual DR Activation)

⚠️ **WARNING**: Multi-region DR not yet implemented. This is a gap.

**Workaround** (Emergency only):

1. **Communicate to users**:
   - Status page: "Service temporarily unavailable"
   - Estimated recovery time

2. **Investigate provider status**:
   - Render: https://status.render.com
   - Vercel: https://www.vercel-status.com
   - Cloudflare: https://www.cloudflarestatus.com

3. **Wait for provider recovery** (primary option)

4. **Emergency rebuild** (if needed):
   ```bash
   # Deploy to alternative region (if available)
   # Requires pre-staged infrastructure
   ```

### Post-Incident

- [ ] Document lessons learned
- [ ] Prioritize multi-region DR implementation
- [ ] Update runbook with actual DR procedures

---

## Scenario 4: Security Breach / Data Leak

### Detection
- Unauthorized access patterns in logs
- Alert from security monitoring
- External report of data exposure

### Immediate Actions (First 15 minutes)

1. **Contain**:
   ```bash
   # Revoke potentially compromised tokens
   # Rotate API keys immediately
   ```

2. **Preserve evidence**:
   - Save logs (don't let them rotate out)
   - Take database snapshot for forensics
   - Document timeline

3. **Notify stakeholders**:
   - Internal: Engineering lead, CTO
   - External: Follow DPDPA 2025 breach notification (72 hours)

### Investigation

1. **Identify scope**:
   - What data was accessed?
   - Which users affected?
   - Timeline of breach

2. **Root cause analysis**:
   - How did attacker gain access?
   - Vulnerability exploited?
   - Insider threat?

### Recovery

1. **Patch vulnerability**
2. **Rotate all credentials**
3. **Force password reset for affected users**
4. **Restore from clean backup if needed**
5. **Enhanced monitoring for 30 days**

### Legal/Compliance

- [ ] DPDPA 2025 breach notification (within 72 hours)
- [ ] Document breach for regulatory reporting
- [ ] Customer notification if PII exposed

---

## Scenario 5: Deployment Gone Wrong

### Detection
- Error rate spike after deployment
- Latency regression
- User complaints

### Immediate Actions

1. **Rollback immediately**:
   ```
   Render Dashboard → bharatmarket-ai → Manual Deploy
   Select previous working commit
   Click "Deploy"
   ```

2. **Verify rollback**:
   ```bash
   curl https://api.bharatmarket.ai/health/ready
   # Monitor for 5 minutes
   ```

3. **Stop the bleeding**:
   - If rollback fails, consider scaling down to 0 and back up
   - Last resort: Delete and recreate service

### Investigation

1. **Review changes**:
   - Git diff between working and broken
   - Identify likely culprit

2. **Reproduce in staging**:
   - Deploy same commit to staging
   - Confirm issue reproducible

3. **Fix forward or revert**:
   - Option A: Create fix, deploy new version
   - Option B: Revert PR, redeploy

---

## Scenario 6: DDoS Attack

### Detection
- Traffic spike from Cloudflare metrics
- Unusual request patterns
- Resource exhaustion alerts

### Response

1. **Verify at edge**:
   - Check Cloudflare dashboard
   - Confirm attack pattern

2. **Enable Cloudflare protections**:
   - Enable "Under Attack" mode
   - Adjust firewall rules
   - Enable rate limiting

3. **Scale backend**:
   - Increase replica count
   - Enable HPA if not already

4. **Block malicious IPs** (if identifiable):
   ```bash
   # Add to Cloudflare firewall rules
   # Or application-level block
   ```

### Post-Attack

- [ ] Analyze attack vector
- [ ] Implement additional protections if needed
- [ ] Document incident

---

## Backup Procedures

### Database Backup

**Automated**: Render manages daily snapshots  
**Manual** (if needed):
```bash
# Export data
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d).sql

# Store securely
aws s3 cp backup_*.sql s3://bharatmarket-backups/
```

### Verification

**Weekly**: Test restore from backup to staging
```bash
# 1. Create test database
# 2. Restore backup
# 3. Run health checks
# 4. Verify data integrity
```

---

## Communication Templates

### Status Page Update (P0)

```
🚨 Incident: Service Unavailable

We are investigating an issue affecting bharatmarket.ai.
All services are currently unavailable.

Impact: Complete service outage
Started: [TIME]
Status: Investigating

Updates will be posted every 30 minutes.
```

### Internal Slack Alert

```
🚨 P0 INCIDENT: Database Failure

Impact: Production database down
Detected: [TIME] by [ALERT_NAME]
Responder: [ON-CALL ENGINEER]

Actions Taken:
- [ ] Verified issue
- [ ] Engaged SRE lead
- [ ] [NEXT STEPS]

Thread for updates: :thread:
```

### Customer Communication (Post-Incident)

```
Subject: Service Incident Resolution - [DATE]

We experienced a service disruption on [DATE] affecting [SERVICE].

Duration: [START TIME] to [END TIME]
Impact: [DESCRIPTION]
Root Cause: [BRIEF EXPLANATION]
Resolution: [WHAT WAS DONE]

We apologize for any inconvenience. Here's what we're doing to prevent recurrence:
[PREVENTION MEASURES]

Questions? Contact support@bharatmarket.ai
```

---

## Testing DR Procedures

### Quarterly DR Drill

**Schedule**: First Monday of quarter, 10 AM IST  
**Duration**: 2 hours  
**Scope**: Rotate through scenarios

**Drill 1**: Database restore from backup  
**Drill 2**: Redis failover and recovery  
**Drill 3**: Deployment rollback  
**Drill 4**: Security incident response (tabletop)

### Documentation

- Record drill results
- Update runbook with lessons learned
- Track improvement over time

---

## Tool Reference

### Quick Commands

```bash
# Health check
curl -s https://api.bharatmarket.ai/health/ready | jq .

# Check logs (Render)
# Dashboard: https://dashboard.render.com/web/srv-xxx/logs

# Check metrics (Grafana)
# http://localhost:3000 (local) or Grafana Cloud

# Database connection test
psql $DATABASE_URL -c "SELECT 1;"

# Redis connection test
redis-cli -u $REDIS_URL ping
```

### Dashboard Links

| Service | URL |
|---------|-----|
| Render Dashboard | https://dashboard.render.com |
| Vercel Dashboard | https://vercel.com/dashboard |
| Cloudflare | https://dash.cloudflare.com |
| GlitchTip | https://glitchtip.bharatmarket.ai |
| Grafana | http://localhost:3000 |

---

## Runbook Maintenance

- **Review**: Quarterly
- **Update**: After each incident
- **Test**: Quarterly DR drill
- **Owner**: SRE Team

---

**END OF DISASTER RECOVERY RUNBOOK**

**Remember**: This is a living document. Update it after every incident.
