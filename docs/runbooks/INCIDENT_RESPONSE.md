# BharatMarket AI - Incident Response Runbook

## Overview
This runbook provides step-by-step procedures for handling common incidents in the BharatMarket AI production environment.

---

## Severity Levels

| Level | Description | Response Time |
|-------|-------------|---------------|
| P0 (Critical) | Complete outage, data loss, security breach | 15 minutes |
| P1 (High) | Major feature degradation | 1 hour |
| P2 (Medium) | Partial degradation, workarounds available | 4 hours |
| P3 (Low) | Minor issues, cosmetic problems | 24 hours |

---

## P0 Incidents

### Database Connection Failure

**Symptoms**:
- 500 errors on API endpoints
- "Database connection failed" in logs
- High error rate in monitoring

**Response**:
1. Check database container/pod status
   ```bash
   kubectl get pods -l app=postgres
   docker-compose ps postgres
   ```

2. Check connection pool exhaustion
   - Review PgBouncer metrics
   - Check active connections: `SELECT count(*) FROM pg_stat_activity;`

3. Immediate actions:
   - Scale PgBouncer if connection limit reached
   - Restart database if unresponsive (last resort)
   - Enable circuit breaker to fail fast

**Rollback**: Enable maintenance mode, serve cached responses

---

### Redis Cache Failure

**Symptoms**:
- Increased database load
- Slow API responses
- Cache miss rate spike

**Response**:
1. Check Redis status:
   ```bash
   redis-cli ping
   kubectl get pods -l app=redis
   ```

2. If Redis down:
   - Restart Redis container
   - Monitor DB load (expect increase)
   - Consider scaling read replicas

**Rollback**: Disable cache-dependent features temporarily

---

### API Service Down

**Symptoms**:
- Health check failures
- Load balancer errors
- Zero traffic in metrics

**Response**:
1. Check pod/container status
2. Review recent deployments
3. Check resource limits (CPU/memory)
4. Check dependency health (DB, Redis)

**Immediate Actions**:
```bash
# Scale up replicas
kubectl scale deployment bharatmarket-ai-api --replicas=5

# Rollback if deployment issue
kubectl rollout undo deployment/bharatmarket-ai-api
```

---

## P1 Incidents

### High Latency (>500ms p95)

**Investigation**:
1. Check database slow query log
2. Review Redis hit rate
3. Check external API dependencies (Gemini, TimeGPT)
4. Analyze recent traffic patterns

**Response**:
- Enable additional caching layers
- Scale API replicas
- Consider rate limiting adjustments

---

### AI Service Degradation

**Symptoms**:
- Prediction timeouts
- LLM cost spikes
- Fallback mechanisms triggered

**Response**:
1. Check external AI provider status
2. Verify API key validity
3. Check rate limits
4. Enable fallback predictions (cached/historical)

---

## Standard Operating Procedures

### Deployment Rollback

```bash
# Kubernetes rollback
kubectl rollout undo deployment/bharatmarket-ai-api

# Docker Compose rollback
docker-compose down
docker-compose up -d --build
```

### Database Migration Rollback

```bash
# Alembic downgrade
alembic downgrade -1

# Full reset (data loss warning)
alembic downgrade base
```

### Log Investigation

```bash
# Kubernetes logs
kubectl logs -l app=bharatmarket-ai-api --tail=500

# Docker logs
docker-compose logs -f backend
```

---

## Communication Templates

### Incident Declaration
```
INCIDENT DECLARED: [P0/P1/P2] - [Brief Description]

Impact: [Service/Feature affected]
Time: [Start time]
Status: Investigating

Next update: [15 min/1 hour]
```

### Status Update
```
UPDATE: [Incident ID]

Status: [Investigating/Mitigating/Resolved]
Progress: [What we've found/done]
ETA: [Estimated resolution time]
```

### All Clear
```
RESOLVED: [Incident ID]

Root Cause: [Brief description]
Resolution: [What fixed it]
Duration: [Total time]
Follow-up: [Action items]
```

---

## Escalation Contacts

| Role | Contact | When to Escalate |
|------|---------|------------------|
| Primary On-Call | [TBD] | All P0/P1 incidents |
| Engineering Lead | [TBD] | P0 > 30 min unresolved |
| Product Manager | [TBD] | Customer-impacting issues |
| Infrastructure | [TBD] | Database/Infra issues |

---

## Post-Incident Review Template

1. **Incident Summary** (What happened)
2. **Timeline** (Key events with timestamps)
3. **Root Cause** (Why it happened)
4. **Impact Assessment** (Users affected, data loss, revenue)
5. **Resolution** (How it was fixed)
6. **Lessons Learned** (What we learned)
7. **Action Items** (Specific tasks with owners)
8. **Prevention** (How to prevent recurrence)

---

## Quick Reference Commands

```bash
# Health checks
curl http://localhost:8000/health/ready
curl http://localhost:8000/health/live

# Database status
psql $DATABASE_URL -c "SELECT count(*) FROM pg_stat_activity;"

# Redis status
redis-cli info stats

# Kubernetes status
kubectl get all -n bharatmarket-ai

# Log aggregation
kubectl logs -l app=bharatmarket-ai-api | grep ERROR
```

---

*Last Updated: April 4, 2026*
*Next Review: [TBD]*
