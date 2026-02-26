# Post-Launch Monitoring Runbook

**BharatMarket AI - Production Monitoring Guide**

**Deployment Date:** 2026-02-26  
**Sprint Completion:** 5 Days to 100% Production Ready  
**Monitoring Period:** First 48 hours critical, Week 1 important

---

## Quick Reference Commands

```bash
# Health check (run every 5 minutes during first hour)
curl -s https://api.bharatmarket.ai/health | jq .

# Campaign generation test
curl -s -w "\nHTTP %{http_code} | Time: %{time_total}s\n" \
  https://api.bharatmarket.ai/api/v1/campaigns/templates/Mumbai/Diwali

# Rate limiting test (should see 429 after 100 requests)
for i in {1..120}; do
  curl -s -o /dev/null -w "%{http_code}\n" \
    https://api.bharatmarket.ai/api/v1/campaigns
done | sort | uniq -c
```

---

## Hour 1: Immediate Verification (Critical)

### 0-15 Minutes: Deployment Verification

| Check | Command | Expected | Action if Failed |
|-------|---------|----------|------------------|
| Service up | `curl /health` | 200 OK | Check Render logs |
| Response time | `time curl /api/v1/campaigns` | <500ms | Check DB connection |
| SSL valid | `curl -v` | TLS 1.3 | Check certificate |
| DNS resolved | `nslookup api.bharatmarket.ai` | Correct IP | Check DNS settings |

### 15-30 Minutes: Core Functionality

| Endpoint | Test | Expected |
|----------|------|----------|
| `GET /health` | Basic check | `status: healthy` |
| `GET /api/v1/campaigns/templates/Mumbai/Diwali` | Templates | 200, 3 templates |
| `POST /api/v1/campaigns/generate` | Generation | 201 or 400 (not 500) |
| `GET /api/v1/predictions` | Predictions | 200 with data |

### 30-60 Minutes: Load & Protection

**Rate Limiting Test:**
```bash
# Should see ~100 successes, ~20 rate limited
curl -s "https://api.bharatmarket.ai/api/v1/campaigns?[1-120]" \
  -o /dev/null -w "%{http_code}\n" | sort | uniq -c
```

**Expected:**
- 100 × 200 OK
- 20 × 429 Too Many Requests

---

## Hours 2-6: Stability Watch

### Render Dashboard Monitoring

**Check every 30 minutes:**

| Metric | Warning Threshold | Critical Threshold |
|--------|-------------------|-------------------|
| CPU Usage | >70% for 5min | >90% for 3min |
| Memory | Growing trend | >85% |
| Response Time | p95 >500ms | p95 >2s |
| Error Rate | >0.1% | >1% |
| Requests/min | Sudden spike | >200 sustained |

**Actions:**
- **Warning:** Monitor closely, prepare to scale
- **Critical:** Enable autoscaling, investigate logs

### Log Monitoring

```bash
# Watch for errors (run in terminal)
while true; do
  render logs --tail=50 | grep -i "error\|exception\|timeout"
  sleep 60
done
```

**Error Patterns to Watch:**
- `Database connection failed` - Check PostgreSQL status
- `Rate limit exceeded` - Normal, but check if legitimate traffic
- `Campaign generation failed` - Check Gemini API quota
- `Request timeout` - Check if timeout is too aggressive

---

## Hours 6-24: First Day Stability

### Database Health

```bash
# Check connection count (from Render PostgreSQL dashboard)
# Should be < 20 active connections

# If high:
# 1. Check for connection leaks
# 2. Verify pool recycling (300s configured)
# 3. Consider scaling PostgreSQL tier
```

### Redis Health

| Metric | Good | Warning | Action |
|--------|------|---------|--------|
| Memory usage | <50% | >70% | Enable eviction |
| Hit rate | >80% | <60% | Check cache keys |
| Connections | <50 | >100 | Check for leaks |

### API Endpoint Performance

**Check every 4 hours:**

```bash
#!/bin/bash
# save as check_performance.sh

ENDPOINTS=(
  "/health"
  "/api/v1/campaigns/templates/Mumbai/Diwali"
  "/api/v1/predictions?city=Mumbai&festival=Diwali"
)

for endpoint in "${ENDPOINTS[@]}"; do
  echo "Testing $endpoint"
  curl -s -w " | HTTP %{http_code} | Time: %{time_total}s\n" \
    "https://api.bharatmarket.ai$endpoint"
done
```

**Expected:**
- Health: <100ms
- Templates: <200ms
- Predictions: <500ms (cached)

---

## Day 2: Quota Reset & Full Feature Test

### Morning: Enable TimeGPT

**Step 1: Update Environment**
```bash
# Render Dashboard → Environment
ENABLE_TIMEGPT=true
# Save → Auto-redeploy
```

**Step 2: Test Predictions**
```bash
# Test TimeGPT endpoint
curl -X POST https://api.bharatmarket.ai/api/v1/predictions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "city": "Mumbai",
    "business_type": "jewelry",
    "metric": "sales",
    "days": 30
  }'

# Expected: 200 with forecast data
```

**Step 3: Verify No Errors**
- Check logs for TimeGPT errors
- Verify response time <2s
- Confirm predictions are reasonable

### Afternoon: Full Feature Verification

| Feature | Test | Expected |
|---------|------|----------|
| Campaign Generation | POST /generate | 201 Created |
| Cultural Validation | POST /validate-cultural | 200 with score |
| Semantic Search | POST /search | 200 with results |
| PDF Export | GET /pdf/{id} | PDF download |
| Email Notification | Trigger campaign | Email sent |
| Webhook | Configure webhook | Callback received |

---

## Week 1: Optimization & Refinement

### Day 3-4: Performance Tuning

**If p95 >500ms:**
1. Identify slow queries
   ```python
   # Add to settings.py temporarily
   SQLALCHEMY_ECHO = True
   ```
2. Check for missing database indexes
3. Optimize Redis cache keys
4. Consider read replicas if read-heavy

**If error rate >0.1%:**
1. Review Sentry errors
2. Check if timeouts too aggressive
3. Verify external APIs responding
4. Adjust rate limits if needed

### Day 5-7: Business Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Campaign generation success | >95% | `/generate` 201 rate |
| Cultural validation pass | >90% | Score >0.8 |
| API uptime | >99.9% | Health check pass rate |
| User satisfaction | >4.5/5 | Post-generation survey |

---

## Monitoring Tools Setup

### Option 1: Render Native Monitoring

**Already configured:**
- Health checks every 30s
- Auto-restart on failure
- Metrics dashboard

### Option 2: UptimeRobot (Free)

```bash
# Setup:
# 1. Create account at uptimerobot.com
# 2. Add monitor:
#    - Type: HTTP(s)
#    - URL: https://api.bharatmarket.ai/health
#    - Interval: 5 minutes
#    - Alert: Email + Slack webhook
```

### Option 3: Sentry Error Tracking

```bash
# Add to environment:
SENTRY_DSN=https://xxx@sentry.io/xxx

# Monitor:
# - Error rate
# - Performance traces
# - User impact
```

---

## Alerting Thresholds

### Critical Alerts (Wake You Up)

| Condition | Threshold | Channel |
|-----------|-----------|---------|
| API down | Health fails 3x | SMS + Email |
| Error rate | >5% | Email + Slack |
| Response time | p95 >5s | Slack |
| Database | Connection pool exhausted | Email |

### Warning Alerts (Check When Convenient)

| Condition | Threshold | Channel |
|-----------|-----------|---------|
| High CPU | >70% for 10min | Slack |
| Rate limiting | >20% of requests | Email |
| Memory growth | >10% increase/day | Slack |
| API latency | p95 >1s | Slack |

---

## Troubleshooting Guide

### Issue: 503 Errors

**Diagnosis:**
```bash
# Check which dependency is down
curl https://api.bharatmarket.ai/health | jq .dependencies
```

**Solutions:**
- PostgreSQL down: Check Render PostgreSQL status
- Redis down: Will auto-recover with DB fallback
- All down: Check Render service status

### Issue: Slow Response Times

**Check:**
1. Database query performance
2. Redis cache hit rate
3. External API latency (Gemini)
4. Render instance tier

**Quick Fix:**
```bash
# Scale up temporarily
# Render Dashboard → Scale → Upgrade instance
```

### Issue: Rate Limiting Legitimate Users

**Adjust:**
```bash
# Increase limit temporarily
RATE_LIMIT_REQUESTS=200  # Was 100
```

**Whitelist:**
- Add known good IPs to bypass
- Or implement tiered limits (authenticated vs anon)

---

## Weekly Review Checklist

### Every Monday

- [ ] Review last week's error logs
- [ ] Check performance metrics trend
- [ ] Verify quota usage (Gemini, TimeGPT)
- [ ] Review rate limiting effectiveness
- [ ] Check for any security alerts

### Monthly

- [ ] Database performance analysis
- [ ] Cost review (Render, APIs)
- [ ] Security patch check
- [ ] Dependency updates
- [ ] Disaster recovery test

---

## Success Metrics (KPIs)

| KPI | Target | Measurement |
|-----|--------|-------------|
| **Availability** | 99.9% | Uptime monitoring |
| **Performance** | p95 <500ms | API response times |
| **Reliability** | <0.1% errors | Error rate tracking |
| **User Satisfaction** | >4.5/5 | Post-campaign survey |
| **API Abuse Prevention** | 0 incidents | Security logs |

---

## Emergency Contacts

| Role | Contact | When to Use |
|------|---------|-------------|
| Primary Dev | You | All issues |
| Render Support | support@render.com | Infrastructure |
| Database Emergency | Render Dashboard | PostgreSQL issues |
| Security Incident | Your security process | Breach suspected |

---

## Remember

> "Everything fails all the time." - Werner Vogels, AWS CTO

**This system is designed to fail gracefully:**
- Database down → 503 in 2s
- Redis down → Slower but works
- AI down → Rule-based fallback
- Everything down → Clear error messages

**You've built resilience, not just functionality.** 🚀

---

*Document Version: 1.0*  
*Last Updated: 2026-02-26*  
*Next Review: 2026-03-05*
