# Staging Deployment Checklist

**Status: Ready for Deployment** ✅

Pre-deployment verification steps for BharatMarket AI backend.

---

## Pre-Deployment (Local)

- [ ] All containers running: `docker-compose ps`
- [ ] Health check passes: `curl http://localhost:8000/health`
- [ ] Rate limiting works: Test 120 requests, expect 100×200 + 20×429
- [ ] No uncommitted changes: `git status`

---

## Render Dashboard Configuration

### Environment Variables

Add these to Render Dashboard → Environment:

```bash
# Core Settings
ENVIRONMENT=staging
DEBUG=false
LOG_LEVEL=INFO

# Database (Render PostgreSQL)
DATABASE_URL=${DATABASE_URL}  # Auto-populated by Render

# Redis (Render Redis)
REDIS_URL=${REDIS_URL}  # Auto-populated by Render

# AI/ML Services (Disabled for quota management)
ENABLE_TIMEGPT=false
ENABLE_VECTOR_SEARCH=true

# Security & Rate Limiting
API_KEY=${API_KEY}  # Generate strong random key
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60
MAX_REQUEST_BODY_BYTES=1048576

# Feature Flags
ENABLE_NEO4J=false
ENABLE_EMAIL_NOTIFICATIONS=false
```

### Build Settings

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health`
- **Health Check Port:** `10000` (or `$PORT`)

---

## Deployment Steps

### Step 1: Commit Changes

```bash
git add .
git commit -m "production-hardening: resilience + rate limiting + graceful degradation"
git push origin main
```

### Step 2: Verify Render Auto-Deploy

1. Open Render Dashboard
2. Check "Deploys" tab for new deployment
3. Wait for "Deploy successful" status
4. Note the staging URL: `https://bharatmarket-api-staging.onrender.com`

---

## Post-Deployment Verification (Staging)

### Health Check

```bash
curl https://bharatmarket-api-staging.onrender.com/health | jq .
```

**Expected:**
```json
{
  "status": "healthy",
  "dependencies": {
    "postgres": "ok",
    "redis": "ok",
    "neo4j": "not_configured"
  }
}
```

### API Endpoints

```bash
# Campaigns endpoint
curl https://bharatmarket-api-staging.onrender.com/api/v1/campaigns/templates/Mumbai/Diwali | jq .

# Predictions endpoint
curl https://bharatmarket-api-staging.onrender.com/api/v1/predictions?city=Mumbai&festival=Diwali | jq .

# Search endpoint
curl -X POST \
  https://bharatmarket-api-staging.onrender.com/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Diwali Mumbai jewelry"}' | jq .
```

### Rate Limiting Test

```bash
#!/bin/bash
# Save as test_rate_limit.sh

URL="https://bharatmarket-api-staging.onrender.com/api/v1/campaigns/templates/Mumbai/Diwali"
COUNT_200=0
COUNT_429=0

for i in {1..120}; do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" $URL)
  if [ "$STATUS" = "200" ]; then
    ((COUNT_200++))
  elif [ "$STATUS" = "429" ]; then
    ((COUNT_429++))
  fi
  echo "Request $i: $STATUS"
done

echo "Results: $COUNT_200 × 200, $COUNT_429 × 429"
```

**Expected:** ~100 × 200, ~20 × 429

---

## Error Handling Verification

### Test Graceful Degradation

1. **Pause PostgreSQL** (Render Dashboard → PostgreSQL → Pause)
2. **Wait 10 seconds**
3. **Test health endpoint:**
   ```bash
   curl https://bharatmarket-api-staging.onrender.com/health
   # Expected: 503 Service Unavailable
   ```
4. **Unpause PostgreSQL**
5. **Verify recovery:** Health check returns 200 within 30 seconds

---

## Production Deployment

After staging validation (24-48 hours):

1. Clone staging service in Render Dashboard
2. Change environment to `production`
3. Update `RATE_LIMIT_REQUESTS=200` (higher limit for production)
4. Enable monitoring/alerting
5. Configure custom domain (if applicable)

---

## Rollback Plan

If issues detected:

1. **Immediate:** Change Render service state to "Suspend"
2. **Investigate:** Check Render logs for errors
3. **Fix:** Push fix to main branch
4. **Redeploy:** Resume service (auto-deploys latest)

---

## Sign-Off

| Check | Status | Sign-Off |
|-------|--------|----------|
| Staging health check | ⬜ | |
| Rate limiting verified | ⬜ | |
| API endpoints working | ⬜ | |
| Error handling tested | ⬜ | |
| Ready for production | ⬜ | |

**Deployed by:** _______________  **Date:** _______________
