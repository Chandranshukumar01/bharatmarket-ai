# Production Release Checklist - BharatMarket AI

**Release Date:** 2026-02-26  
**Version:** 1.0.0  
**Status:** 🚀 READY FOR DEPLOYMENT

---

## Pre-Flight Verification (30 minutes)

### 1. Code Verification
```bash
cd e:/MBA CSE project/bharatmarket-ai

# Verify all 14 days of work
git log --oneline -15
# Expected: 14 commits covering all sprints

# Verify no uncommitted changes
git status
# Expected: working tree clean

# Verify build
docker-compose build backend
# Expected: successful build
```

### 2. Environment Variables Check
Required in Render Dashboard:
- [ ] `DATABASE_URL` - PostgreSQL connection
- [ ] `REDIS_URL` - Redis connection  
- [ ] `GOOGLE_API_KEY` - Gemini API
- [ ] `CLERK_SECRET_KEY` - Authentication
- [ ] `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` - Frontend auth
- [ ] `ADMIN_API_KEY` - Auto-generated via Render
- [ ] `ENABLE_TIMEGPT=false` - Until quota reset
- [ ] `ENABLE_VECTOR_SEARCH=true` - Active
- [ ] `RATE_LIMIT_REQUESTS=100` - API protection
- [ ] `ENABLE_SELF_HEALING=true` - Auto-recovery

### 3. Infrastructure Check
- [ ] Render Blueprint `infrastructure/render.yaml` deployed
- [ ] Database `bharatmarket-db` created
- [ ] Redis `bharatmarket-redis` connected
- [ ] GitHub Actions secrets configured
- [ ] S3 backup bucket ready

---

## Deployment Steps (15 minutes)

### Step 1: Deploy Infrastructure
```bash
# Deploy via Render Blueprint
render blueprint apply infrastructure/render.yaml

# Or manual deploy via git
git checkout main
git merge day14-final-release  # Or your feature branch
git push origin main
```

### Step 2: Verify Deployment
```bash
# Wait for deploy (usually 2-3 minutes)
sleep 120

# Run smoke tests
./scripts/production_smoke_test.sh

# Expected: All tests pass
```

### Step 3: Post-Deploy Verification
| Check | Command | Expected |
|-------|---------|----------|
| Health | `curl /health` | 200, status: healthy |
| API | `curl /api/v1/campaigns/templates/Mumbai/Diwali` | 200, <500ms |
| Rate Limit | Send 110 requests | ~100×200, ~10×429 |
| Admin | `curl /admin/usage` | JSON with costs |

---

## 48-Hour Monitoring Plan

### Hour 1: Immediate Watch
- [ ] Render dashboard: CPU <70%
- [ ] Response time p95 <500ms
- [ ] Error rate <0.1%
- [ ] Logs: No critical errors

### Hours 2-6: Stability Check
- [ ] Self-healing: No interventions needed
- [ ] Cache hit rate >75%
- [ ] Database connections stable
- [ ] Memory usage flat

### Hours 6-24: Performance Baseline
- [ ] 99th percentile latency recorded
- [ ] Throughput capacity measured
- [ ] Error patterns identified
- [ ] Cost tracking validated

### Day 2: Quota Reset Day
When API quotas reset:
```bash
# Enable AI services
render env set bharatmarket-api ENABLE_TIMEGPT=true

# Test TimeGPT
curl -X POST https://api.bharatmarket.ai/api/v1/predictions \
  -d '{"city":"Mumbai","metric":"sales","days":30}'

# Test Vector Search  
curl -X POST https://api.bharatmarket.ai/api/v1/search \
  -d '{"query":"jewelry","limit":5}'
```

---

## Rollback Plan

### Trigger Conditions
- Error rate >5%
- Response time p95 >5s for >10min
- Database connectivity issues
- Cascade failures

### Rollback Steps (5 minutes)
```bash
# Revert to previous version
git revert HEAD --no-edit
git push origin main

# Or manual rollback via Render
deroll deploy bharatmarket-api <previous_deploy_id>

# Verify rollback
./scripts/production_smoke_test.sh
```

---

## Final Security Checklist

| Control | Status | Evidence |
|---------|--------|----------|
| Input validation | ✅ | All Pydantic models |
| Rate limiting | ✅ | 100 req/min per IP |
| Audit logging | ✅ | `audit_logging.py` middleware |
| Timeout protection | ✅ | 8s global, 5s DB |
| Secrets management | ✅ | Render env vars, no hardcoding |
| CORS configured | ✅ | Origin validation |
| HTTPS only | ✅ | Render default |
| SQL injection protection | ✅ | SQLAlchemy ORM |
| XSS protection | ✅ | Security headers |
| Self-healing | ✅ | Auto-recovery enabled |

---

## Documentation Status

| Document | Location | Status |
|----------|----------|--------|
| README | `/README.md` | ✅ Updated |
| API Docs | `/docs` (Swagger) | ✅ Auto-generated |
| Deployment Guide | `/docs/STAGING_DEPLOYMENT_CHECKLIST.md` | ✅ Complete |
| Production Runbook | `/docs/PRODUCTION_LAUNCH_RUNBOOK.md` | ✅ Complete |
| Post-Launch Monitoring | `/docs/POST_LAUNCH_MONITORING_RUNBOOK.md` | ✅ Complete |
| PR Description | `/docs/GITHUB_PR_DESCRIPTION.md` | ✅ Complete |
| Smoke Test Script | `/scripts/production_smoke_test.sh` | ✅ Ready |
| Backup Script | `/scripts/backup.py` | ✅ Ready |
| Infrastructure as Code | `/infrastructure/render.yaml` | ✅ Ready |

---

## Support Contacts

| Role | Contact | Escalation |
|------|---------|------------|
| Primary Dev | You | - |
| Render Support | support@render.com | 24h response |
| Emergency Hotline | +91-XXX-XXX-XXXX | P0 incidents |

---

## Success Criteria

✅ **Availability**: 99.9% uptime target  
✅ **Performance**: p95 <500ms  
✅ **Reliability**: <0.1% error rate  
✅ **Security**: Zero critical vulnerabilities  
✅ **Compliance**: Audit logs complete  
✅ **Cost**: <$1 per 1K requests  

---

## Sign-Off

**Deployed by:** _______________  
**Date:** _______________  
**Time:** _______________  
**Git Commit:** _______________  

**Verified by:** _______________  
**All smoke tests passed:** ☐  
**Monitoring dashboard active:** ☐  
**On-call schedule confirmed:** ☐  

---

## Post-Release Notes

*Document any issues, learnings, or follow-ups here:*



---

**🚀 BharatMarket AI v1.0.0 - Production Ready**
