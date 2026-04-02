# CI/CD Pipelines & Deployment Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI CI/CD & Deployment Production Readiness Assessment

**Purpose**: This document defines the continuous integration, deployment pipelines, environment management, and rollback procedures required for safe, automated, and auditable production releases.

**Scope**:
- GitHub Actions workflows (12 pipelines)
- Build, test, and deployment stages
- Static analysis and security scanning integration
- Deployment environments (dev/staging/prod)
- Rollback and canary deployment procedures
- Observability integration (alerts, metrics)

**Operational Use**:
- CI/CD troubleshooting reference
- Deployment procedure documentation
- Incident response for deployment failures
- Compliance audit evidence

---

## 2. Pipeline Inventory

### 2.1 GitHub Actions Workflows

| Workflow | File | Triggers | Purpose | Status |
|----------|------|----------|---------|--------|
| **CI/CD Pipeline** | `ci-cd.yml` | Push/PR to main,develop | Main pipeline (test, lint, deploy) | ✅ Active |
| **Quality Gates** | `quality-gates.yml` | Push/PR to main,develop | Comprehensive testing | ✅ Active |
| **Unit Tests** | `unit-tests.yml` | PR to main | Fast unit tests | ✅ Active |
| **Integration Tests** | `integration-tests.yml` | PR to main | Integration with services | ✅ Active |
| **Smoke Tests** | `smoke-tests.yml` | Schedule (1/day) | Health checks | ✅ Active |
| **CodeQL** | `codeql.yml` | Push to main, Schedule | Security analysis | ✅ Active |
| **Container Security** | `container-security.yml` | Push to main | Trivy scanning | ✅ Active |
| **Deploy Render** | `deploy-render.yml` | Push to main | Production deployment | ✅ Active |
| **Keepalive** | `keepalive.yml` | Schedule | Prevent free tier sleep | ✅ Active |
| **Full Manual Audit** | `full-manual-audit.yml` | Manual trigger | Comprehensive audit | ✅ Active |
| **Hybrid Audit** | `hybrid-audit.yml` | Manual trigger | Partial audit | ✅ Active |
| **Test Stages** | `test-stages.yml` | Manual trigger | Test categorization | ✅ Active |
| **Backup** | `backup.yml` | Schedule | Data backup | ✅ Active |

### 2.2 Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DEVELOPER WORKFLOW                                   │
│  Local Dev → Feature Branch → PR → Review → Merge → Deploy                  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      GITHUB ACTIONS PIPELINES                               │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         CI/CD PIPELINE (ci-cd.yml)                  │   │
│  │                                                                     │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐   │   │
│  │  │  Test   │─▶│  Lint   │─▶│  Build  │─▶│  Scan   │─▶│ Deploy  │   │   │
│  │  │  Job    │  │  Job    │  │  Job    │  │  Job    │  │  Job    │   │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘   │   │
│  │       │            │            │            │            │       │   │
│  │       ▼            ▼            ▼            ▼            ▼       │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐   │   │
│  │  │PostgreSQL│  │  Ruff   │  │Frontend │  │ Trivy   │  │ Render  │   │   │
│  │  │  Redis  │  │  MyPy   │  │  Build  │  │ Bandit  │  │ Deploy  │   │   │
│  │  │ pytest  │  │ Bandit  │  │         │  │         │  │         │   │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      QUALITY GATES (quality-gates.yml)              │   │
│  │                                                                     │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐        │   │
│  │  │ Unit Tests │ │  Coverage  │ │Integration │ │   Load    │        │   │
│  │  │   (<30s)   │ │  (85% min) │ │  (<5min)   │ │  (skip)   │        │   │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘        │   │
│  │                                                                     │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐                      │   │
│  │  │Performance │ │  Security  │ │ Test Coll. │                      │   │
│  │  │    Gate    │ │    Scan    │ │ Validation │                      │   │
│  │  └────────────┘ └────────────┘ └────────────┘                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DEPLOYMENT TARGETS                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                      │
│  │   STAGING    │  │  PRODUCTION  │  │   MONITOR    │                      │
│  │  (develop)   │  │    (main)    │  │  (GlitchTip) │                      │
│  │              │  │              │  │              │                      │
│  │ • Render     │  │ • Render     │  │ • Health     │                      │
│  │ • Vercel     │  │ • Vercel     │  │ • Metrics    │                      │
│  └──────────────┘  └──────────────┘  └──────────────┘                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Pipeline Stages & Gating Rules

### 3.1 CI/CD Pipeline Stages

```yaml
# .github/workflows/ci-cd.yml

jobs:
  # Stage 1: Test (Required for all)
  test:
    runs-on: ubuntu-latest
    services:
      postgres: { image: postgres:15 }
      redis: { image: redis:7 }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest tests/ --cov=backend --cov-report=xml
      - run: alembic current && alembic check
      - run: docker-compose config -q
    outputs:
      coverage: ${{ steps.coverage.outputs.coverage }}

  # Stage 2: Lint (Parallel with test)
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install ruff mypy bandit
      - run: ruff check backend/ --output-format=github
      - run: mypy backend/ --ignore-missing-imports
      - run: bandit -r backend/ -f screen -ii

  # Stage 3: Architecture Governance
  architecture-governance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python scripts/arch-lint.py --scan backend/ --ci-mode
      - run: pytest tests/architecture/ -v --maxfail=1

  # Stage 4: Frontend Build
  frontend-build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
      - run: npm ci
        working-directory: frontend/next-app
      - run: npm run build
        working-directory: frontend/next-app
        env:
          NEXT_PUBLIC_API_URL: http://localhost:8000/api/v1
          NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY: ${{ secrets.CLERK_PUBLISHABLE_KEY }}

  # Stage 5: Security Scan
  security-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aquasecurity/trivy-action@57a97c7
        with:
          scan-type: 'fs'
          format: 'sarif'
          output: 'trivy-results.sarif'

  # Stage 6: Deploy to Production
  deploy-production:
    needs: [test, lint, frontend-build]
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - name: Deploy to Render
        env:
          RENDER_DEPLOY_HOOK: ${{ secrets.RENDER_DEPLOY_HOOK }}
        run: |
          curl -X POST "$RENDER_DEPLOY_HOOK"
          # Poll health endpoint for 10 minutes
          for i in {1..20}; do
            sleep 30
            STATUS=$(curl -sf https://api.bharatmarket.ai/health/ready | jq -r '.status')
            [ "$STATUS" = "healthy" ] && exit 0
          done
          exit 1
```

### 3.2 Quality Gates Configuration

```yaml
# .github/workflows/quality-gates.yml

jobs:
  unit-tests:
    name: Unit Tests (<30s target)
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: |
          pip install -r requirements.txt
          pip install pytest pytest-asyncio pytest-xdist
      - run: |
          pytest tests/ -m "unit" -x --tb=line \
            --ignore=tests/integration \
            --ignore=tests/e2e \
            --ignore=tests/load \
            -n auto

  coverage-gate:
    name: Coverage Gate (85% minimum)
    needs: unit-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov pytest-asyncio
      - run: |
          pytest tests/ \
            --ignore=tests/integration \
            --ignore=tests/e2e \
            --ignore=tests/load \
            --cov=backend \
            --cov-report=xml \
            --cov-report=term-missing
      - run: |
          python scripts/check_coverage.py --min-coverage=85 --xml-file=coverage.xml --verbose

  integration-tests:
    name: Integration Tests (<5 minutes target)
    needs: unit-tests
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
          POSTGRES_DB: test_db
        ports:
          - 5432:5432
      redis:
        image: redis:7
        ports:
          - 6379:6379
    steps:
      - uses: actions/checkout@v4
      - run: |
          pip install -r requirements.txt
          pip install pytest pytest-asyncio
      - run: |
          pytest tests/integration/ -v --tb=short \
            -m "integration and not slow" \
            --timeout=300
        env:
          DATABASE_URL: postgresql://test:test@localhost:5432/test_db
          REDIS_URL: redis://localhost:6379/0

  quality-gates-summary:
    name: Quality Gates Summary
    runs-on: ubuntu-latest
    needs: [unit-tests, coverage-gate, integration-tests]
    if: always()
    steps:
      - name: Generate summary
        run: |
          echo "# Quality Gates Summary" >> $GITHUB_STEP_SUMMARY
          echo "| Gate | Status |" >> $GITHUB_STEP_SUMMARY
          echo "|------|--------|" >> $GITHUB_STEP_SUMMARY
          echo "| Unit Tests | ${{ needs.unit-tests.result }} |" >> $GITHUB_STEP_SUMMARY
          echo "| Coverage (85%) | ${{ needs.coverage-gate.result }} |" >> $GITHUB_STEP_SUMMARY
          echo "| Integration Tests | ${{ needs.integration-tests.result }} |" >> $GITHUB_STEP_SUMMARY
```

### 3.3 Gating Rules Matrix

| Gate | Must Pass | Blocks Deploy | Time Limit | Failure Action |
|------|-----------|---------------|------------|---------------|
| **Unit Tests** | ✅ Yes | ✅ Yes | 30s | PR blocked |
| **Coverage 85%** | ✅ Yes | ✅ Yes | 2 min | PR blocked |
| **Integration Tests** | ✅ Yes | ✅ Yes | 5 min | PR blocked |
| **Lint (Ruff)** | ✅ Yes | ✅ Yes | 1 min | PR blocked |
| **Type Check (MyPy)** | ✅ Yes | ✅ Yes | 2 min | PR blocked |
| **Bandit (MEDIUM+)** | ✅ Yes | ✅ Yes | 1 min | PR blocked |
| **Architecture Tests** | ✅ Yes | ✅ Yes | 1 min | PR blocked |
| **Frontend Build** | ✅ Yes | ✅ Yes | 3 min | PR blocked |
| **Security Scan** | ⚠️ No (warn) | ❌ No | 2 min | Alert only |
| **Load Tests** | ❌ No (skip) | ❌ No | N/A | Not in CI |

---

## 4. Static Analysis & Linting

### 4.1 Code Quality Tools

| Tool | Purpose | Configuration | Failure Threshold |
|------|---------|--------------|-------------------|
| **Ruff** | Fast Python linter | `pyproject.toml` | Any error |
| **MyPy** | Type checking | `pyproject.toml` | Any error |
| **Bandit** | Security linting | Inline ignore comments | MEDIUM+ severity |
| **CodeQL** | Semantic analysis | `.github/codeql.yml` | All alerts |

### 4.2 Ruff Configuration

```toml
# pyproject.toml (assumed)
[tool.ruff]
line-length = 100
target-version = "py312"
select = [
    "E",   # pycodestyle errors
    "F",   # Pyflakes
    "I",   # isort
    "N",   # pep8-naming
    "W",   # pycodestyle warnings
    "UP",  # pyupgrade
    "B",   # flake8-bugbear
    "C4",  # flake8-comprehensions
    "SIM", # flake8-simplify
]
ignore = ["E501"]  # Line too long (handled by formatter)

[tool.ruff.pydocstyle]
convention = "google"
```

### 4.3 MyPy Configuration

```toml
# pyproject.toml (assumed)
[tool.mypy]
python_version = "3.12"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = false
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_ignores = true
warn_no_return = true
warn_unreachable = true
ignore_missing_imports = true
```

---

## 5. Security Scans

### 5.1 SAST Integration

```yaml
# Bandit (in ci-cd.yml)
- name: Run Bandit
  run: |
    bandit -r backend/ -f json -o bandit-report.json -ii
    bandit -r backend/ -f screen -ii  # Only fail on MEDIUM+
  # Upload report as artifact
  continue-on-error: false

# CodeQL (in codeql.yml)
- name: Initialize CodeQL
  uses: github/codeql-action/init@v3
  with:
    languages: python
    queries: security-extended,security-and-quality
```

### 5.2 Container Scanning

```yaml
# Trivy (in container-security.yml)
- name: Run Trivy vulnerability scanner
  uses: aquasecurity/trivy-action@57a97c7
  with:
    scan-type: 'fs'
    scan-ref: '.'
    format: 'sarif'
    output: 'trivy-results.sarif'

- name: Upload Trivy scan results
  uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: 'trivy-results.sarif'
  continue-on-error: true
```

### 5.3 Dependency Scanning

```yaml
# Safety (in quality-gates.yml)
- name: Check dependencies with Safety
  run: safety check || echo "Safety check completed"
  # Note: Currently doesn't fail CI
```

---

## 6. Deployment Environments

### 6.1 Environment Inventory

| Environment | Branch | URL | Purpose | Data |
|-------------|--------|-----|---------|------|
| **Development** | Feature branches | `localhost` | Local development | Local DB |
| **Staging** | `develop` | `staging.bharatmarket.ai` | Pre-prod testing | Staging DB |
| **Production** | `main` | `bharatmarket.ai` | Live customers | Production DB |

### 6.2 Render Deployment

```yaml
# .github/workflows/deploy-render.yml
name: Deploy to Render

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger Render Deployment
        env:
          RENDER_DEPLOY_HOOK: ${{ secrets.RENDER_DEPLOY_HOOK }}
          RENDER_HEALTH_URL: ${{ secrets.RENDER_HEALTH_URL }}
        run: |
          if [ -z "$RENDER_DEPLOY_HOOK" ]; then
            echo "⚠️ RENDER_DEPLOY_HOOK not set, skipping deployment"
            exit 0
          fi
          
          echo "🚀 Triggering Render deployment..."
          curl -X POST "$RENDER_DEPLOY_HOOK"
          
          echo "⏳ Waiting for deployment to complete..."
          for i in {1..20}; do
            sleep 30
            echo "Attempt $i/20: Checking health..."
            
            HEALTH_RESPONSE=$(curl -sf "$RENDER_HEALTH_URL" 2>/dev/null || echo '{}')
            STATUS=$(echo "$HEALTH_RESPONSE" | jq -r '.status // "unknown"')
            
            if [ "$STATUS" = "healthy" ] || [ "$STATUS" = "degraded" ]; then
              echo "✅ Deployment successful! Status: $STATUS"
              exit 0
            fi
            echo "   Status: $STATUS (waiting...)"
          done
          
          echo "❌ Deployment health check failed after 10 minutes"
          exit 1

      - name: Verify Frontend Deployment
        env:
          VERCEL_URL: ${{ secrets.VERCEL_URL }}
        run: |
          echo "🔍 Verifying frontend deployment..."
          sleep 30
          
          FRONTEND_STATUS=$(curl -sf -o /dev/null -w "%{http_code}" "$VERCEL_URL" 2>/dev/null || echo "000")
          
          if [ "$FRONTEND_STATUS" = "200" ] || [ "$FRONTEND_STATUS" = "307" ]; then
            echo "✅ Frontend is accessible (HTTP $FRONTEND_STATUS)"
          else
            echo "⚠️ Frontend may have issues (HTTP $FRONTEND_STATUS)"
          fi
```

### 6.3 Vercel Deployment

Vercel deployment is automatic via GitHub integration:
- Push to `develop` → Preview deployment
- Push to `main` → Production deployment
- PR opened → Preview deployment with unique URL

---

## 7. Rollback Procedures

### 7.1 Rollback Triggers

| Trigger | Detection | Response Time |
|---------|-----------|---------------|
| Health check failure | `/health/ready` returns 503 | 30 seconds |
| Error rate spike | > 1% 5xx errors | 5 minutes |
| Latency regression | p95 > 500ms | 10 minutes |
| Manual decision | Team member decides | Immediate |

### 7.2 Render Rollback

```bash
# Method 1: Dashboard (fastest)
1. Log into Render Dashboard
2. Navigate to service: bharatmarket-ai
3. Click "Manual Deploy"
4. Select previous commit from dropdown
5. Click "Deploy"

# Method 2: CLI (if render-cli available)
render rollback --service bharatmarket-ai --to <commit-sha>

# Method 3: Git revert (safest)
git revert <bad-commit>
git push origin main  # Triggers new deployment with old code
```

### 7.3 Vercel Rollback

```bash
# Via Vercel Dashboard
1. Go to vercel.com/dashboard
2. Select project: bharatmarket-ai
3. Go to "Deployments" tab
4. Find last known good deployment
5. Click "Promote to Production"

# Via CLI
vercel --version  # Check current
vercel rollback   # Interactive rollback
```

### 7.4 Database Rollback

```bash
# If migration caused issue
alembic downgrade -1  # Rollback one migration

# Restore from backup (if needed)
# Use Render dashboard to restore PostgreSQL snapshot
```

### 7.5 Rollback Verification

```bash
# Health check
watch -n 5 'curl -s https://api.bharatmarket.ai/health/ready | jq .'

# Error rate check
# View in GlitchTip or Grafana dashboard

# Traffic check
# Verify load balancer sending traffic
```

---

## 8. Observability Integration

### 8.1 CI/CD Metrics

| Metric | Source | Dashboard | Alert |
|--------|--------|-----------|-------|
| **Build duration** | GitHub Actions | GitHub Insights | > 10 min |
| **Test duration** | pytest | Grafana | > 5 min |
| **Coverage** | pytest-cov | PR comment | < 85% |
| **Failed builds** | GitHub Actions | GitHub Insights | > 3 in 1 hour |
| **Deployment duration** | Render API | Grafana | > 10 min |
| **Rollback events** | Manual | Incident log | Any |

### 8.2 Alert Hooks

```yaml
# Post-deployment alert (in ci-cd.yml)
- name: Notify on Failure
  if: failure()
  uses: slackapi/slack-github-action@v1
  with:
    payload: |
      {
        "text": "🚨 Deployment failed for ${{ github.sha }}"
      }
  env:
    SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}
```

### 8.3 Deployment Annotations

Deployments are annotated in:
- **GlitchTip**: Release tracking
- **Grafana**: Deployment markers on graphs
- **Logs**: Structured logging with version tag

---

## 9. Evidence Collection

### 9.1 CI/CD Artifacts

| Artifact | Workflow | Retention | Path |
|----------|----------|-----------|------|
| **Coverage report** | ci-cd.yml | 90 days | `coverage.xml` |
| **Bandit report** | ci-cd.yml | 90 days | `bandit-report.json` |
| **Trivy scan** | container-security.yml | 90 days | `trivy-results.sarif` |
| **Architecture report** | ci-cd.yml | 30 days | `architecture-report.json` |
| **Test results** | quality-gates.yml | 30 days | JUnit XML |
| **Build logs** | ci-cd.yml | 30 days | GitHub UI |

### 9.2 Deployment Logs

| Log Source | Location | Retention |
|------------|----------|-----------|
| **GitHub Actions** | GitHub UI / Artifacts | 90 days |
| **Render** | Render Dashboard | 7 days |
| **Application** | GlitchTip / Log stream | 7 days |
| **Vercel** | Vercel Dashboard | 7 days |

---

## 10. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| **Pipeline Coverage** | 25% | 85 | 90% | 🟡 |
| **Gating Rules** | 25% | 70 | 90% | 🟡 |
| **Security Scans** | 20% | 75 | 90% | 🟡 |
| **Rollback Capability** | 20% | 60 | 85% | 🟡 |
| **Observability** | 10% | 50 | 80% | 🔴 |
| **TOTAL** | 100% | **70** | **85%** | **🟡** |

---

## 11. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| CICD-001 | Implement load tests in CI | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| CICD-002 | Add canary deployment | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| CICD-003 | Implement Slack alerts | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| CICD-004 | Add Grafana deployment annotations | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| CICD-005 | Document staging environment | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| CICD-006 | Create runbook for rollback | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| CICD-007 | Implement DAST in pipeline | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| CICD-008 | Add deployment approval gates | <OWNER> | P3 | <DATE> | 🔴 Not Started |

---

## 12. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| DevOps Lead | | | |
| QA Engineer | | | |
| Release Manager | | | |
| Engineering Lead | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 1 month>
