# Appendices: Templates & Scripts

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Production Readiness Templates & Scripts

**Purpose**: Practical templates, code snippets, and scripts for implementing and validating production readiness requirements.

**Scope**:
- Smoke test code snippets
- CI/CD pipeline templates
- Security scan scripts
- On-call runbook templates
- Alert-to-runbook linking examples
- Command reference

---

## 2. Smoke Test Templates

### 2.1 Backend Health Check Script

```bash
#!/bin/bash
# scripts/smoke_test_backend.sh

set -e

API_URL="${API_URL:-https://api.bharatmarket.ai}"
TIMEOUT=10

echo "🔍 Running backend smoke tests against $API_URL"

# Test 1: Health check
echo "1️⃣ Testing /health/ready..."
HEALTH=$(curl -sf -m $TIMEOUT "$API_URL/health/ready" || echo '{}')
STATUS=$(echo "$HEALTH" | jq -r '.status // "unknown"')

if [ "$STATUS" = "healthy" ] || [ "$STATUS" = "degraded" ]; then
    echo "✅ Health check passed (status: $STATUS)"
else
    echo "❌ Health check failed (status: $STATUS)"
    exit 1
fi

# Test 2: Debug echo (latency baseline)
echo "2️⃣ Testing /debug/echo..."
START=$(date +%s%N)
curl -sf -m $TIMEOUT "$API_URL/debug/echo" > /dev/null || exit 1
END=$(date +%s%N)
LATENCY=$(( (END - START) / 1000000 ))
echo "✅ Echo latency: ${LATENCY}ms"

# Test 3: Campaign generation (with auth)
echo "3️⃣ Testing /api/v1/campaigns/generate..."
curl -sf -m 30 -X POST "$API_URL/api/v1/campaigns/generate" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TEST_TOKEN" \
  -d '{"city":"jaipur","business_type":"jewelry","festival":"diwali_2024","budget":25000}' \
  > /dev/null || echo "⚠️ Campaign generation failed (may be expected without valid token)"

echo "✅ Smoke tests completed"
```

### 2.2 Frontend Health Check Script

```bash
#!/bin/bash
# scripts/smoke_test_frontend.sh

set -e

FRONTEND_URL="${FRONTEND_URL:-https://bharatmarket-ai.vercel.app}"
TIMEOUT=10

echo "🔍 Running frontend smoke tests against $FRONTEND_URL"

# Test 1: Homepage loads
echo "1️⃣ Testing homepage..."
STATUS=$(curl -sf -o /dev/null -w "%{http_code}" -m $TIMEOUT "$FRONTEND_URL")
if [ "$STATUS" = "200" ] || [ "$STATUS" = "307" ]; then
    echo "✅ Homepage accessible (HTTP $STATUS)"
else
    echo "❌ Homepage failed (HTTP $STATUS)"
    exit 1
fi

# Test 2: Key assets present
echo "2️⃣ Testing static assets..."
if curl -sf -o /dev/null -m $TIMEOUT "$FRONTEND_URL/favicon.ico"; then
    echo "✅ Favicon accessible"
else
    echo "⚠️ Favicon not found"
fi

# Test 3: Dashboard loads (authenticated)
echo "3️⃣ Testing dashboard redirect..."
RESPONSE=$(curl -sf -L -o /dev/null -w "%{url_effective}" -m $TIMEOUT "$FRONTEND_URL/dashboard" || echo "failed")
if echo "$RESPONSE" | grep -q "sign-in"; then
    echo "✅ Dashboard redirects to auth (expected)"
else
    echo "⚠️ Dashboard behavior unexpected"
fi

echo "✅ Frontend smoke tests completed"
```

### 2.3 Database Connectivity Test

```python
# scripts/smoke_test_db.py

import asyncio
import asyncpg
import sys
from urllib.parse import urlparse

async def test_postgres():
    """Test PostgreSQL connectivity."""
    dsn = "postgresql://..."  # From env
    try:
        conn = await asyncpg.connect(dsn=dsn, timeout=10)
        result = await conn.fetchval("SELECT 1")
        await conn.close()
        assert result == 1
        print("✅ PostgreSQL connection successful")
        return True
    except Exception as e:
        print(f"❌ PostgreSQL connection failed: {e}")
        return False

async def test_redis():
    """Test Redis connectivity."""
    import redis.asyncio as redis
    try:
        r = redis.from_url("redis://...", socket_timeout=10)
        await r.ping()
        await r.close()
        print("✅ Redis connection successful")
        return True
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        return False

async def main():
    results = await asyncio.gather(
        test_postgres(),
        test_redis(),
        return_exceptions=True
    )
    
    if all(r is True for r in results):
        print("✅ All database smoke tests passed")
        sys.exit(0)
    else:
        print("❌ Some database tests failed")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 3. CI/CD Pipeline Templates

### 3.1 DAST Scanning Pipeline

```yaml
# .github/workflows/dast.yml
name: DAST Security Scan

on:
  schedule:
    - cron: '0 3 * * 1'  # Weekly Monday 3 AM
  workflow_dispatch:

jobs:
  zap_scan:
    runs-on: ubuntu-latest
    steps:
      - name: ZAP Baseline Scan
        uses: zaproxy/action-baseline@v0.12.0
        with:
          target: 'https://api.bharatmarket.ai'
          rules_file_name: '.zap/rules.tsv'
          cmd_options: '-a'
          
      - name: Upload ZAP Report
        uses: actions/upload-artifact@v4
        with:
          name: zap-report
          path: report_*.html
          retention-days: 90
```

### 3.2 Load Test Pipeline

```yaml
# .github/workflows/load-tests.yml
name: Load Tests

on:
  schedule:
    - cron: '0 4 * * 0'  # Weekly Sunday 4 AM
  workflow_dispatch:

jobs:
  load-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      
      - name: Install Locust
        run: pip install locust
      
      - name: Run Load Test
        run: |
          locust -f tests/load/locustfile_advanced.py \
            --host https://api.bharatmarket.ai \
            --headless \
            -u 1000 \
            -r 100 \
            --run-time 300s \
            --csv=load_test_results
        env:
          API_KEY: ${{ secrets.TEST_API_KEY }}
      
      - name: Upload Results
        uses: actions/upload-artifact@v4
        with:
          name: load-test-results
          path: load_test_results_*.csv
          retention-days: 90
      
      - name: Check RPS Threshold
        run: |
          # Parse results and fail if p95 > 500ms
          python scripts/check_load_threshold.py \
            --csv load_test_results_stats.csv \
            --p95-max 500
```

### 3.3 Coverage Reporting Pipeline

```yaml
# .github/workflows/coverage.yml
name: Coverage Report

on:
  push:
    branches: [main, develop]

jobs:
  coverage:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov pytest-asyncio
      
      - name: Run tests with coverage
        run: |
          pytest tests/ --cov=backend \
            --cov-report=xml \
            --cov-report=html \
            --cov-report=term
      
      - name: Upload to Codecov
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage.xml
          fail_ci_if_error: false
          verbose: true
      
      - name: Generate Coverage Badge
        run: |
          pip install coverage-badge
          coverage-badge -o coverage.svg -f
      
      - name: Upload Badge
        uses: actions/upload-artifact@v4
        with:
          name: coverage-badge
          path: coverage.svg
```

---

## 4. Security Scan Scripts

### 4.1 Comprehensive Security Scan

```bash
#!/bin/bash
# scripts/security_scan.sh

set -e

echo "🔒 Running comprehensive security scan"

# 1. Bandit (SAST)
echo "1️⃣ Running Bandit..."
bandit -r backend/ -f json -o reports/bandit-report.json || true
bandit -r backend/ -f screen -ii

# 2. pip-audit (Dependency vulnerabilities)
echo "2️⃣ Running pip-audit..."
pip install pip-audit
pip-audit --format=json --output=reports/pip-audit.json || true

# 3. Safety check
echo "3️⃣ Running Safety..."
pip install safety
safety check --json --output reports/safety-report.json || true

# 4. Detect secrets
echo "4️⃣ Running detect-secrets..."
detect-secrets scan > reports/secrets-scan.json || true

# 5. Trivy filesystem scan
echo "5️⃣ Running Trivy..."
trivy fs --scanners vuln,secret,config --format json --output reports/trivy-report.json . || true

echo "✅ Security scan complete. Reports in reports/"
```

### 4.2 Pre-commit Security Hooks

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/PyCQA/bandit
    rev: 1.7.5
    hooks:
      - id: bandit
        args: ["-ii", "-ll"]
        files: backend/.*

  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.4.0
    hooks:
      - id: detect-secrets
        args: ['--baseline', '.secrets.baseline']
        exclude: package.lock.json

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: check-added-large-files
      - id: check-merge-conflict
      - id: check-json
      - id: check-yaml
      - id: detect-private-key
```

---

## 5. On-Call Runbook Templates

### 5.1 General Incident Response

```markdown
# Runbook: General Incident Response

## Detection
- [ ] Alert received via PagerDuty/Slack
- [ ] Verify alert is not a false positive
- [ ] Check if multiple services affected

## Initial Assessment (5 min)
1. Check status page: https://status.bharatmarket.ai
2. Check error dashboard: GlitchTip/Grafana
3. Check recent deployments: GitHub Actions
4. Check infrastructure status: Render/Vercel

## Communication (10 min)
- [ ] Post in #incidents Slack channel
- [ ] Update status page if user-facing
- [ ] Notify stakeholders if > 30 min expected

## Troubleshooting
### If API is down:
1. Check `/health/ready` response
2. Check PostgreSQL connection
3. Check Redis connection
4. Check recent error logs

### If frontend is down:
1. Check Vercel dashboard
2. Check API health
3. Check CDN status

## Resolution
- [ ] Fix issue or rollback deployment
- [ ] Verify health checks pass
- [ ] Update status page
- [ ] Post-mortem within 24 hours
```

### 5.2 Database Outage Runbook

```markdown
# Runbook: Database Outage

## Symptoms
- `/health/ready` returns 503
- PostgreSQL connection errors in logs
- Error rate spike

## Immediate Actions
1. Check PostgreSQL status in Render dashboard
2. Check connection pool usage
3. If connection limit reached:
   - Restart backend pods (kills stale connections)
   - Scale up connection pool temporarily

## If PostgreSQL is down:
1. Check Render status page for outages
2. If Render issue: Wait for resolution
3. If application issue:
   - Check connection string
   - Verify network connectivity
   - Check for long-running queries

## Fallback
- Application enters "degraded mode"
- Redis cache still functional
- Notify users of reduced functionality

## Post-Recovery
- [ ] Verify all connections healthy
- [ ] Check for data consistency
- [ ] Review slow query log
- [ ] Document root cause
```

### 5.3 High Latency Runbook

```markdown
# Runbook: High Latency (p95 > 500ms)

## Diagnosis
1. Check which endpoints affected:
   ```bash
   curl https://api.bharatmarket.ai/metrics
   ```

2. Check database performance:
   - Slow query log
   - Connection pool saturation
   - Lock contention

3. Check external service latency:
   - TimeGPT response times
   - Gemini response times
   - Redis latency

## Common Causes & Fixes

### Database Slow Queries
- Identify queries in pg_stat_statements
- Add missing indexes
- Kill long-running queries

### Redis Slow
- Check memory usage
- Check for big keys
- Restart Redis if needed

### External API Slow
- Check if circuit breaker opened
- Verify fallback is active
- Consider rate limiting

### Memory Leak
- Restart pods if memory > 90%
- Check for unclosed connections
- Profile with py-spy
```

---

## 6. Alert-to-Runbook Linking

### 6.1 Alert Manager Configuration

```yaml
# config/alerts.yml

groups:
  - name: api_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.01
        for: 2m
        labels:
          severity: critical
          runbook_url: https://docs.bharatmarket.ai/runbooks/high-error-rate
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value }}% for {{ $labels.endpoint }}"

      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 0.5
        for: 5m
        labels:
          severity: warning
          runbook_url: https://docs.bharatmarket.ai/runbooks/high-latency
        annotations:
          summary: "High latency detected"
          description: "p95 latency is {{ $value }}s"

      - alert: DatabaseConnectionsHigh
        expr: postgresql_stat_activity_count > 80
        for: 5m
        labels:
          severity: warning
          runbook_url: https://docs.bharatmarket.ai/runbooks/database-connections
        annotations:
          summary: "Database connections high"
          description: "{{ $value }} connections in use"

      - alert: ServiceDown
        expr: up{job="bharatmarket-api"} == 0
        for: 1m
        labels:
          severity: critical
          runbook_url: https://docs.bharatmarket.ai/runbooks/service-down
        annotations:
          summary: "Service is down"
          description: "API is not responding to health checks"
```

### 6.2 Slack Alert Format

```json
{
  "attachments": [
    {
      "color": "danger",
      "title": "🚨 Critical: High Error Rate",
      "text": "Error rate is 5.2% for /api/v1/campaigns/generate",
      "fields": [
        {
          "title": "Severity",
          "value": "Critical",
          "short": true
        },
        {
          "title": "Runbook",
          "value": "<https://docs.bharatmarket.ai/runbooks/high-error-rate|View Runbook>",
          "short": true
        }
      ],
      "actions": [
        {
          "name": "grafana",
          "text": "View Grafana",
          "type": "button",
          "url": "https://grafana.bharatmarket.ai/d/api-dashboard"
        },
        {
          "name": "rollback",
          "text": "Rollback",
          "type": "button",
          "url": "https://dashboard.render.com/rollback"
        }
      ]
    }
  ]
}
```

---

## 7. Command Reference

### 7.1 Python Commands (Windows - use py -3.12)

```bash
# Run tests
py -3.12 -m pytest tests/ -v

# Run tests with coverage
py -3.12 -m pytest tests/ --cov=backend --cov-report=html

# Run specific test file
py -3.12 -m pytest tests/test_example.py -v

# Run unit tests only
py -3.12 -m pytest tests/ -m "unit" -n auto

# Run integration tests
py -3.12 -m pytest tests/integration/ -v

# Architecture tests
py -3.12 -m pytest tests/architecture/ -v

# Check coverage
py -3.12 scripts/check_coverage.py --min-coverage=85 --xml-file=coverage.xml

# Start development server
py -3.12 -m uvicorn backend.api.main:app --reload --port 8000

# Run migrations
py -3.12 -m alembic upgrade head
py -3.12 -m alembic current
py -3.12 -m alembic history

# Security scan
py -3.12 -m bandit -r backend/ -f screen
py -3.12 -m safety check
```

### 7.2 Docker Commands

```bash
# Build image
docker build -t bharatmarket-ai:latest .

# Run with docker-compose
docker-compose up -d
docker-compose logs -f backend
docker-compose down

# Run specific service
docker-compose up -d postgres redis

# Scale backend
docker-compose up -d --scale backend=4

# View logs
docker-compose logs backend | tail -100

# Execute command in container
docker-compose exec backend bash
```

### 7.3 Load Testing Commands

```bash
# Basic Locust test
locust -f tests/load/locustfile.py --host http://localhost:8000

# Headless load test
locust -f tests/load/locustfile_advanced.py \
  --host http://localhost:8000 \
  --headless \
  -u 1000 \
  -r 100 \
  --run-time 300s \
  --csv=results

# Distributed load test
locust -f tests/load/locustfile_advanced.py --master
locust -f tests/load/locustfile_advanced.py --worker --master-host=localhost

# Apache Bench (simple)
ab -n 10000 -c 100 http://localhost:8000/health/ready
```

### 7.4 Kubernetes Commands

```bash
# Apply manifests
kubectl apply -f k8s/

# Check status
kubectl get pods
kubectl get svc
kubectl get hpa

# View logs
kubectl logs -f deployment/bharatmarket-ai-api

# Port forward
kubectl port-forward svc/bharatmarket-ai-api 8000:8000

# Scale manually
kubectl scale deployment bharatmarket-ai-api --replicas=10

# Check HPA status
kubectl get hpa bharatmarket-ai-hpa
```

### 7.5 Git Commands

```bash
# Feature workflow
git checkout -b feature/new-feature
git add .
git commit -m "feat: add new feature"
git push origin feature/new-feature
# Create PR via GitHub

# Hotfix workflow
git checkout main
git pull origin main
git checkout -b hotfix/critical-fix
git add .
git commit -m "fix: critical bug"
git push origin hotfix/critical-fix
# Create PR, fast-track review

# Rollback
git revert <bad-commit-sha>
git push origin main
```

---

## 8. Quick Reference Card

### 8.1 Emergency Numbers

| Situation | Action | Command/Contact |
|-----------|--------|-----------------|
| **API Down** | Check health | `curl https://api.bharatmarket.ai/health/ready` |
| **High Errors** | View logs | Render Dashboard → Logs |
| **Slow Queries** | Check PostgreSQL | `SELECT * FROM pg_stat_statements ORDER BY total_time DESC;` |
| **Need Rollback** | Deploy previous | Render Dashboard → Manual Deploy |
| **Security Incident** | Page security | PagerDuty → Security Escalation |
| **Data Breach** | Execute DR plan | Follow `runbooks/data-breach.md` |

### 8.2 Useful URLs

| Service | URL |
|---------|-----|
| **Production API** | https://api.bharatmarket.ai |
| **Production Frontend** | https://bharatmarket-ai.vercel.app |
| **Health Check** | https://api.bharatmarket.ai/health/ready |
| **Grafana** | http://localhost:3000 (local) |
| **Prometheus** | http://localhost:9090 (local) |
| **Render Dashboard** | https://dashboard.render.com |
| **Vercel Dashboard** | https://vercel.com/dashboard |
| **GlitchTip** | https://glitchtip.bharatmarket.ai |

### 8.3 Python Version Reminder

⚠️ **Always use `py -3.12` on Windows** (not `python` or `py`)

```bash
# ✅ Correct
py -3.12 -m pytest tests/
py -3.12 -m uvicorn backend.api.main:app

# ❌ Wrong
python -m pytest tests/
py -m pytest tests/
```

---

**END OF APPENDICES**

**Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 3 months>
