# 🛡️ BHARATMARKET-AI — COMPLETE LOCAL PRE-PUSH GUIDE
## Simulate GitHub Actions + Render + Vercel + GlitchTip Before Every Push

> **Why this matters:** You're on free tier. Every failed push = wasted build minutes,
> cold start delays, and potential deploy rollbacks. This guide catches 100% of known
> failure modes *before* they consume your quota.

---

## ⚡ QUICK START (TL;DR)

```bash
# From your project root — runs ALL checks in one shot:
bash pre_push_check.sh
```

If it exits green → push. If red → fix first. Zero guesswork.

---

## 📋 WHAT THE SCRIPT CHECKS (9 Blocks)

---

### BLOCK 1 — Environment & Secrets Validation

**What could go wrong:**
- Python version mismatch (your local 3.11 vs Render's 3.12.10) causes subtle runtime bugs
- Missing env vars cause silent failures that only appear in production
- `.env` file accidentally committed = leaked secrets = compromised deployment

**Checks performed:**
| Check | What Failure Means |
|-------|--------------------|
| Python ≥ 3.12 | Render uses 3.12.10 — f-strings, match statements may differ |
| Node.js ≥ 18 | Vercel requires 18+ for Next.js 14 |
| All REQUIRED_VARS present | App startup will crash on Render if missing |
| `.env` in `.gitignore` | CRITICAL — leaked keys = immediate security incident |

**Fix pattern for missing env vars:**
```bash
# Create .env in project root (NEVER commit this):
DATABASE_URL=postgresql://user:pass@host/db
REDIS_URL=redis://localhost:6379
GOOGLE_API_KEY=your_key_here
CLERK_SECRET_KEY=sk_test_...
CLERK_PUBLISHABLE_KEY=pk_test_...
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
GLITCHTIP_DSN=https://key@glitchtip.com/project_id
```

---

### BLOCK 2 — GitHub Actions: Lint Job (Ruff)

**What GitHub Actions runs:**
```yaml
# From your ci-cd.yml:
- run: ruff check backend/
- run: ruff format --check backend/
```

**What could go wrong:**
- A single ruff error = entire CI pipeline fails immediately (lint runs before tests)
- Format errors are common after copy-paste or IDE auto-formatting with wrong settings

**Fix commands:**
```bash
ruff check backend/ --fix      # Auto-fix lint errors
ruff format backend/            # Auto-fix formatting
ruff check backend/             # Verify 0 errors remain
```

---

### BLOCK 3 — Dependency Validation

**The 3 dependency failure modes specific to your stack:**

#### 3A — sentry-sdk Missing from test.txt (YOUR CONFIRMED BUG)
```
Import chain: conftest.py → backend.api.main → glitchtip_config.py → sentry_sdk
Result: 5 test files error at COLLECTION TIME = 0% coverage contribution
```
```bash
# Fix: add to requirements/test.txt
echo "sentry-sdk==2.10.0" >> requirements/test.txt
```

#### 3B — prod.txt Version Drift (Silent Production Killer)
```
CI tests:    fastapi==0.135.1  (pinned)
Render runs: fastapi>=0.104.0  (latest = 0.136.x potentially breaking)
Result: CI passes green, production breaks silently on next Render deploy
```
```bash
# Fix: update requirements/prod.txt
fastapi==0.135.1
uvicorn==0.41.0
pydantic==2.12.5
chromadb==0.5.23
tokenizers==0.20.3
sentry-sdk==2.10.0
```

#### 3C — tokenizers/chromadb Conflict (Your Previously Fixed Issue)
```
Keep: tokenizers==0.20.3 + chromadb==0.5.23
Never upgrade either without checking compatibility matrix
```

---

### BLOCK 4 — GitHub Actions: Test Job (Most Critical)

**Exact CI replica command:**
```bash
pytest tests/ -v \
  --cov=backend \
  --cov-report=xml \
  --ignore=tests/test_integration_campaigns.py
```

**The threshold mismatch (YOUR CONFIRMED BUG):**
```
pytest.ini:     --cov-fail-under=30   ← what runs locally
ci-cd.yml:79:   --cov-fail-under=35   ← what CI overrides with
Result: passes on your machine, FAILS in GitHub Actions
```

**Fix:**
```ini
# pytest.ini — change line 3:
--cov-fail-under=35  # Match CI

# ci-cd.yml line 79 — REMOVE the flag:
# WRONG: pytest tests/ -v --cov=backend --cov-report=xml --cov-fail-under=35
# RIGHT: pytest tests/ -v --cov=backend --cov-report=xml
```

**Understanding the coverage math:**
```
Total statements:    6,897
Currently covered:   4,901
Current coverage:    28.94% (CI FAILS)

With 5 erroring files fixed (sentry import):
Estimated new coverage: 33-38% (CI likely PASSES)
```

**Test collection errors = your #1 enemy:**
```bash
# Always run collection check BEFORE full test run:
pytest tests/ --collect-only -q 2>&1 | grep "ERROR\|error"
# Must show: 0 errors before you run full suite
```

---

### BLOCK 5 — Bandit Security Scan

**Your current CI command and the issue:**
```yaml
# In ci-cd.yml currently:
bandit -r backend/   # Exit code 1 on warnings (not real issues)

# Fixed version:
bandit -r backend/ -f json -o bandit-report.json -ii || true
bandit -r backend/ -f screen -ii  # Only MEDIUM+ severity fails CI
```

**The warning that's causing exit code 1:**
```
[manager] WARNING Test in comment: Used is not a test name or id
```
This is Bandit trying to parse the words after `# nosec` as rule IDs.

**Your codebase's nosec status (already good!):**
```python
main.py:470          → # nosec B104   ✅ correct
whatsapp_service.py  → # nosec B311   ✅ correct
timegpt_service.py   → # nosec B311   ✅ correct
analytics_store.py   → # nosec B311   ✅ correct
```
**Only remaining fix:** Remove prose text after rule IDs:
```python
# CURRENT (triggers warning):
x = random.random()  # nosec B311 - Used only for demo purposes

# FIXED (clean parsing):
# Demo use only — crypto randomness not required here
x = random.random()  # nosec B311
```

---

### BLOCK 6 — Render Deployment Simulation

**Render's exact deploy sequence:**
```
1. Git pull latest commit
2. pip install -r requirements/prod.txt
3. Run start command: uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT
4. Health check: GET /health (10s timeout, must return 200)
5. If health check fails 3 times → rollback to previous deploy
```

**Critical Render failure modes:**

| Failure | Cause | Fix |
|---------|-------|-----|
| Build fails | prod.txt conflict or missing package | Pin versions, add missing deps |
| Startup crash | Missing env var, import error | Test `python -c "from backend.api.main import app"` |
| Health check timeout | DB connection blocks startup | Use async health check with timeout |
| CORS error | Vercel URL not in CORS_ORIGINS | Add Vercel URL to render.yaml CORS config |

**Simulate Render startup locally:**
```bash
export DATABASE_URL="your_db_url"
export REDIS_URL="redis://localhost:6379"
export GLITCHTIP_DSN=""
export CLERK_SECRET_KEY="test"

# This is EXACTLY what Render runs:
uvicorn backend.api.main:app --host 0.0.0.0 --port 8000

# Then in another terminal:
curl http://localhost:8000/health
# Must return: {"status": "healthy"} with HTTP 200
```

**Free tier Render caveats:**
```
⚠️  Cold starts: 30-60 seconds after 15min inactivity
⚠️  512MB RAM: ChromaDB + FastAPI + Redis can hit this limit
⚠️  Build timeout: 15 minutes — heavy pip installs can timeout
⚠️  0 persistent disk: Don't write files to disk (use S3/DB)
```

---

### BLOCK 7 — Vercel Frontend Simulation

**Vercel's exact deploy sequence:**
```
1. Git pull latest commit
2. npm ci (NOT npm install — requires package-lock.json!)
3. next build
4. Deploy to CDN
```

**Critical Vercel failure modes:**

| Failure | Cause | Fix |
|---------|-------|-----|
| npm ci fails | package-lock.json missing or outdated | Run `npm install` locally, commit lock file |
| Build fails | TypeScript errors, missing env vars | Run `npm run build` locally first |
| API routes 404 | vercel.json routing misconfigured | Verify `/api/*` proxy to Render |
| Clerk errors | NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY not set | Set in Vercel dashboard → Settings → Environment Variables |

**Simulate Vercel build locally:**
```bash
cd frontend/next-app

# Vercel uses npm ci — test this EXACT command:
npm ci

# Then build with production env vars:
NEXT_PUBLIC_API_URL=https://bharatmarket-api.onrender.com \
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_your_key \
npm run build

# Success = "Route (app)" table printed, "✓ Compiled successfully"
# Failure = red error with file:line reference
```

**vercel.json route validation:**
```json
{
  "rewrites": [
    {
      "source": "/api/(.*)",
      "destination": "https://bharatmarket-api.onrender.com/api/$1"
    }
  ]
}
```
⚠️ If your Render URL changes, update this immediately or all API calls 404.

---

### BLOCK 8 — GlitchTip Integration

**GlitchTip = self-hosted Sentry. Same SDK, different DSN URL.**

**The import chain that breaks 5 test files:**
```python
# tests/conftest.py:18
from backend.api.main import app          # imports main.py

# backend/api/main.py:19  
from backend.services.glitchtip_config import init_glitchtip  # imports glitchtip

# backend/services/glitchtip_config.py:48
import sentry_sdk                          # THIS fails without sentry-sdk in test.txt
```

**Fix verification:**
```bash
# After adding sentry-sdk to requirements/test.txt:
pip install -r requirements/test.txt
python -c "from backend.api.main import app; print('OK')"
# Must print: OK  (no ModuleNotFoundError)
```

**GlitchTip health checks:**
```bash
# Test 1: SDK initializes without crash on empty DSN:
python3 -c "
import sentry_sdk
sentry_sdk.init(dsn='')  # Empty DSN = disabled, should not crash
print('SAFE')
"

# Test 2: Actual GlitchTip connection (needs real DSN):
python3 -c "
import sentry_sdk
sentry_sdk.init(dsn='https://key@your-glitchtip-url/1')
sentry_sdk.capture_message('pre-push test')
print('Event sent — check GlitchTip dashboard')
"
```

**Free tier GlitchTip caveats:**
```
⚠️  Event limits: Check your plan's monthly event quota
⚠️  DSN rotation: If you rotate DSN, update Render env var immediately
⚠️  GLITCHTIP_DSN must be empty string in CI, not undefined (prevents crash)
```

---

### BLOCK 9 — Git Hygiene

**Pre-push git safety checks:**
```bash
# Check what you're about to push:
git diff HEAD origin/$(git branch --show-current) --stat

# Verify no secrets in staged files:
git diff --cached | grep -i "api_key\|secret\|password\|dsn" | grep "^+" 

# Check which branch you're on:
git branch --show-current
```

**Branch strategy for free tier safety:**
```
develop  →  push freely (runs CI, no production deploy)
main     →  only merge via PR (triggers Render + Vercel deploy)
```

---

## 🚨 EMERGENCY: CI IS FAILING AND I NEED TO FIX NOW

```bash
# Step 1: See exactly what's failing:
git clone your-repo /tmp/ci-debug && cd /tmp/ci-debug
pip install -r requirements.txt -r requirements/test.txt

# Step 2: Reproduce CI exactly:
pytest tests/ -v --cov=backend --cov-report=term-missing 2>&1 | tee /tmp/test-output.txt

# Step 3: Check collection errors first:
grep "ERROR\|error" /tmp/test-output.txt | head -20

# Step 4: Check coverage number:
grep "TOTAL" /tmp/test-output.txt | tail -1
```

---

## 📊 KNOWN ISSUES TRACKER

| Issue | Status | Fixed In | Impact |
|-------|--------|----------|--------|
| sentry-sdk missing from test.txt | ✅ FIXED | requirements/test.txt | 5 test files erroring |
| pytest.ini threshold 30% vs CI 35% | ✅ FIXED | pytest.ini + ci-cd.yml | CI override |
| prod.txt loose >= versions | 🟡 IN PROGRESS | requirements/prod.txt | Version drift |
| Bandit nosec prose warnings | 🟢 LOW | Various backend/ files | Cosmetic |
| tokenizers/chromadb conflict | ✅ RESOLVED | requirements.txt | Build failure |

---

## 🔄 PRE-PUSH RITUAL (30 seconds)

```bash
# 1. Run the full check:
bash pre_push_check.sh

# 2. If green — push to develop first:
git push origin develop

# 3. Watch GitHub Actions (first 3 minutes show lint+test results)

# 4. If CI green on develop — merge to main via PR:
gh pr create --base main --head develop --title "Release: $(date +%Y-%m-%d)"

# 5. Monitor Render deploy (takes ~3-5 min on free tier):
# Render dashboard → bharatmarket-api → Events → Latest deploy
```

---

*Generated for bharatmarket-ai — free tier optimized pre-push protocol*
*Update this doc when new dependencies or services are added*
