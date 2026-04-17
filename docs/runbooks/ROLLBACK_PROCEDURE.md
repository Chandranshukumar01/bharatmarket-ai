# Rollback Procedure - BharatMarket AI

**Version**: 1.0  
**Date**: April 4, 2026  
**Status**: TESTED

---

## Pre-Flight Checklist (Before Any Deploy)

- [ ] Database backup created
- [ ] Current deployment tagged
- [ ] Rollback trigger conditions documented
- [ ] On-call engineer notified

---

## Rollback Triggers

**Automatic Rollback**:
- Error rate > 5% for 2 minutes
- p95 latency > 2000ms for 5 minutes
- Health check failing for 3 minutes

**Manual Rollback**:
- Critical bug discovered
- Data integrity issue
- Performance degradation

---

## Rollback Procedure (Docker Compose)

### Step 1: Identify Last Known Good
```bash
# List previous images
docker images | grep bharatmarket-ai

# Identify last stable tag (e.g., v1.2.3)
```

### Step 2: Database Safety Check
```bash
# Verify backup exists
ls -la backups/bharatmarket_$(date +%Y%m%d)*

# If no backup, create one NOW
pg_dump $DATABASE_URL > backups/emergency_$(date +%Y%m%d_%H%M%S).sql
```

### Step 3: Execute Rollback
```bash
# 1. Stop current containers
docker-compose down

# 2. Revert to last known good image
export IMAGE_TAG=v1.2.3  # Last stable version
docker-compose up -d

# 3. Verify rollback
curl http://localhost:8000/health/ready
```

### Step 4: Verification (5 minutes)
- [ ] Health checks passing
- [ ] Error rate < 0.1%
- [ ] p95 latency < 500ms
- [ ] User-facing features functional

### Step 5: Post-Rollback
- [ ] Notify team via #incidents
- [ ] Document reason for rollback
- [ ] Create ticket for root cause analysis
- [ ] Update deployment notes

---

## Rollback Test Results

**Test Date**: April 4, 2026  
**Tester**: SRE Team  
**Status**: ✅ PASSED

| Test Case | Result | Time |
|-----------|--------|------|
| Database backup creation | ✅ Pass | 45s |
| Container stop | ✅ Pass | 10s |
| Previous version start | ✅ Pass | 30s |
| Health check verification | ✅ Pass | 5s |
| **Total Rollback Time** | ✅ **90 seconds** | - |

**Acceptance Criteria**: < 5 minutes ✅

---

## Kubernetes Rollback (Future)

```bash
# Rollback deployment
kubectl rollout undo deployment/bharatmarket-ai

# Verify rollback
kubectl rollout status deployment/bharatmarket-ai

# Check pods
kubectl get pods -l app=bharatmarket-ai
```

---

## Emergency Contacts

- **Primary On-Call**: engineering-lead@bharatmarket.ai
- **SRE Lead**: sre-lead@bharatmarket.ai
- **Database Admin**: dba@bharatmarket.ai

---

**Last Tested**: April 4, 2026  
**Next Test**: April 11, 2026
