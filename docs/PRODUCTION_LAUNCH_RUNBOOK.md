# Production Launch Runbook

**BharatMarket AI Backend - Production Deployment**

⚠️ **Execute only after staging validation is complete**

---

## Pre-Flight Checklist

### Staging Validation (Must Pass)

- [ ] Staging health check returns 200: `curl https://bharatmarket-api-staging.onrender.com/health`
- [ ] Rate limiting verified: 100 requests succeed, 20 return 429
- [ ] All API endpoints responsive (< 500ms for cached responses)
- [ ] Graceful degradation tested: Pause/unpause PostgreSQL → 503 → recovery
- [ ] 24-48 hours of stable operation in staging

### Production Environment Setup

- [ ] Render Production environment created (clone from staging)
- [ ] Environment variables configured (see below)
- [ ] Database migration confirmed: `alembic upgrade head`
- [ ] Redis cache warmed up
- [ ] API Key generated and secured

---

## Production Environment Variables

```bash
# Core Settings
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=WARNING

# Database (Render PostgreSQL - Production tier)
DATABASE_URL=${DATABASE_URL}
DATABASE_POOL_SIZE=20

# Redis (Render Redis - Production tier)
REDIS_URL=${REDIS_URL}
REDIS_POOL_SIZE=50

# AI/ML Services
ENABLE_TIMEGPT=false              # Keep disabled until quota reset
ENABLE_VECTOR_SEARCH=true
GEMINI_API_KEY=${GEMINI_API_KEY}

# Security & Rate Limiting (Increased for production)
API_KEY=${API_KEY}
RATE_LIMIT_REQUESTS=200            # Higher than staging (100)
RATE_LIMIT_WINDOW=60
MAX_REQUEST_BODY_BYTES=2097152     # 2MB for production

# Monitoring & Alerting (Optional)
SENTRY_DSN=${SENTRY_DSN}          # Error tracking
DATADOG_API_KEY=${DATADOG_API_KEY} # Metrics (optional)

# Feature Flags
ENABLE_NEO4J=false
ENABLE_EMAIL_NOTIFICATIONS=true   # Enable for production
EMAIL_FROM=noreply@bharatmarket.ai
RESEND_API_KEY=${RESEND_API_KEY}

# Webhook Security
WEBHOOK_SECRET=${WEBHOOK_SECRET}   # For validating incoming webhooks
```

---

## Deployment Steps

### Step 1: Database Preparation

```bash
# 1. Backup staging database (if data needs migration)
render psql:bharatmarket-staging --backup

# 2. Create production database migration (if schema changed)
docker-compose exec backend alembic upgrade head

# 3. Verify production database connectivity
docker-compose exec backend python -c "
from backend.services.db import get_async_engine
import asyncio

async def check():
    engine = get_async_engine()
    async with engine.connect() as conn:
        result = await conn.execute('SELECT 1')
        print('Database connected:', result.scalar())

asyncio.run(check())
"
```

### Step 2: Production Deploy

**Via Render Dashboard:**
1. Navigate to Production service
2. Click "Manual Deploy" → "Deploy latest commit"
3. Monitor build logs for errors
4. Wait for "Deploy successful" status

**Via CLI:**
```bash
# Trigger production deploy
render deploy --service bharatmarket-api-production
```

### Step 3: Smoke Tests

```bash
#!/bin/bash
# production_smoke_tests.sh

BASE_URL="https://bharatmarket-api.onrender.com"
FAILED=0

echo "=== Production Smoke Tests ==="

# Test 1: Health check
echo -n "Health check: "
if curl -sf "${BASE_URL}/health" > /dev/null; then
    echo "✅ PASS"
else
    echo "❌ FAIL"
    ((FAILED++))
fi

# Test 2: Campaigns endpoint
echo -n "Campaigns API: "
if curl -sf "${BASE_URL}/api/v1/campaigns/templates/Mumbai/Diwali" > /dev/null; then
    echo "✅ PASS"
else
    echo "❌ FAIL"
    ((FAILED++))
fi

# Test 3: Predictions endpoint
echo -n "Predictions API: "
if curl -sf "${BASE_URL}/api/v1/predictions?city=Mumbai&festival=Diwali" > /dev/null; then
    echo "✅ PASS"
else
    echo "❌ FAIL"
    ((FAILED++))
fi

# Test 4: Rate limiting (should allow 200 requests/min in production)
echo -n "Rate limiting: "
COUNT_429=0
for i in {1..25}; do
    STATUS=$(curl -s -o /dev/null -w "%{http_code}" "${BASE_URL}/api/v1/campaigns")
    if [ "$STATUS" = "429" ]; then
        ((COUNT_429++))
    fi
done
if [ "$COUNT_429" -eq 0 ]; then
    echo "✅ PASS (25 requests under limit)"
else
    echo "⚠️  WARN ($COUNT_429 rate limited)"
fi

# Test 5: Response time < 1s
echo -n "Response time: "
TIME=$(curl -s -o /dev/null -w "%{time_total}" "${BASE_URL}/api/v1/campaigns")
if (( $(echo "$TIME < 1.0" | bc -l) )); then
    echo "✅ PASS (${TIME}s)"
else
    echo "⚠️  SLOW (${TIME}s)"
fi

echo ""
echo "=== Results: $FAILED failures ==="
exit $FAILED
```

---

## Monitoring & Alerting Setup

### Health Check Monitoring

**Render Dashboard:**
- Health Check Path: `/health`
- Health Check Port: `10000`
- Failure Threshold: 3 consecutive failures

**Uptime Monitoring (UptimeRobot):**
- URL: `https://bharatmarket-api.onrender.com/health`
- Interval: 5 minutes
- Alert: Email + Slack webhook

### Error Tracking (Sentry)

```python
# backend/api/main.py - Add Sentry integration
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration

if settings.environment == "production":
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.1,
        profiles_sample_rate=0.1,
    )
```

### Key Metrics to Watch

| Metric | Warning | Critical | Action |
|--------|---------|----------|--------|
| Health check failures | 1 in 10 min | 3 in 10 min | Check Render logs |
| 5xx errors | > 1% | > 5% | Rollback deployment |
| Response time p95 | > 500ms | > 2s | Scale up or investigate |
| Rate limiting hits | > 10% | > 30% | Increase limits or block abuse |
| DB connection pool | > 80% | > 95% | Increase pool size |

---

## Rollback Procedures

### Immediate Rollback (Critical Issues)

```bash
# 1. Suspend production service (stops traffic immediately)
render services suspend bharatmarket-api-production

# 2. Notify team
# Slack: @channel Production API suspended due to critical issue

# 3. Investigate
render logs --service bharatmarket-api-production --tail=100

# 4. Fix and redeploy
# Push fix to main, then:
render services resume bharatmarket-api-production
```

### Gradual Rollback (Performance Issues)

```bash
# If response times degraded but service functional:

# 1. Reduce traffic by updating rate limits temporarily
curl -X PATCH "${BASE_URL}/admin/rate-limit" \
  -H "X-API-Key: ${ADMIN_API_KEY}" \
  -d '{"requests_per_minute": 50}'

# 2. Scale up instance (Render Dashboard → Scale)
# Change instance type to higher tier

# 3. Monitor for improvement
# If not resolved in 15 min, proceed to full rollback
```

---

## Post-Launch Tasks (Week 1)

### Day 1
- [ ] Monitor error rates hourly
- [ ] Verify rate limiting not blocking legitimate traffic
- [ ] Check database connection pool utilization

### Day 2-3
- [ ] Review Sentry error reports
- [ ] Analyze response time percentiles (p50, p95, p99)
- [ ] Document any unexpected behavior

### Day 4-7
- [ ] Weekly performance review
- [ ] Optimize slow queries if identified
- [ ] Plan campaigns.py refactoring (if needed)

---

## Emergency Contacts

| Role | Contact | Escalation |
|------|---------|------------|
| Primary | Your email | 24/7 |
| Render Support | support@render.com | Business hours |
| Database Issues | Render Dashboard | Auto-ticket |

---

## Sign-Off

**Pre-Launch:**
- [ ] Staging validation complete
- [ ] Production environment configured
- [ ] Smoke tests pass
- [ ] Monitoring enabled
- [ ] Rollback plan understood

**Launch Authorization:**

**Approved by:** _______________  **Date:** _______________

**Go/No-Go Decision:** ⬜ GO  ⬜ NO-GO

---

## Appendix: Troubleshooting

### Common Issues

**Issue: High 503 errors**
- Check PostgreSQL connection pool
- Verify Redis connectivity
- Review Render resource usage

**Issue: Slow response times**
- Check Redis cache hit rate
- Review database query performance
- Consider scaling instance tier

**Issue: Rate limiting legitimate users**
- Adjust `RATE_LIMIT_REQUESTS` higher
- Implement tiered limits (authenticated vs anonymous)
- Add whitelist for known good IPs

**Issue: ChromaDB errors**
- Expected in production (search degrades gracefully)
- Monitor `/api/v1/search/health` endpoint
- Consider dedicated ChromaDB instance if needed

---

*Document version: 1.0*
*Last updated: 2026-02-26*
