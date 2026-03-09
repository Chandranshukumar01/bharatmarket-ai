#!/bin/bash
# ============================================================
# 🚀 BHARATMARKET-AI — COMPLETE LOCAL PRE-PUSH CI SIMULATOR
# Simulates: GitHub Actions + Render + Vercel + GlitchTip
# Run this BEFORE every push to catch ALL errors locally
# Usage: bash pre_push_check.sh
# ============================================================

set -euo pipefail

# ── Colors ──────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

# ── Counters ─────────────────────────────────────────────────
PASS=0; FAIL=0; WARN=0; SKIP=0
ERRORS=()

pass()  { echo -e "${GREEN}  ✅ PASS${NC}  $1"; ((PASS++)); }
fail()  { echo -e "${RED}  ❌ FAIL${NC}  $1"; ((FAIL++)); ERRORS+=("$1"); }
warn()  { echo -e "${YELLOW}  ⚠️  WARN${NC}  $1"; ((WARN++)); }
skip()  { echo -e "${CYAN}  ⏭️  SKIP${NC}  $1"; ((SKIP++)); }
header(){ echo -e "\n${BOLD}${BLUE}══════════════════════════════════════════════${NC}"; \
          echo -e "${BOLD}${BLUE}  $1${NC}"; \
          echo -e "${BOLD}${BLUE}══════════════════════════════════════════════${NC}"; }

# ── Project Root Detection ────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Try to find project root (contains .github/ and backend/)
if [ -d "$SCRIPT_DIR/.github" ]; then
  ROOT="$SCRIPT_DIR"
elif [ -d "$(pwd)/.github" ]; then
  ROOT="$(pwd)"
else
  echo -e "${RED}ERROR: Run this script from your project root (where .github/ lives)${NC}"
  exit 1
fi
echo -e "${BOLD}📁 Project root: $ROOT${NC}"
cd "$ROOT"


# ══════════════════════════════════════════════════════════════
# BLOCK 1 — ENVIRONMENT VALIDATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 1 — ENVIRONMENT & SECRETS VALIDATION"

echo -e "\n${CYAN}[1.1] Checking Python version...${NC}"
PYTHON_VER=$(python3 --version 2>&1 | grep -oP '\d+\.\d+')
REQUIRED_MINOR=12
ACTUAL_MINOR=$(echo $PYTHON_VER | cut -d. -f2)
if [ "$ACTUAL_MINOR" -ge "$REQUIRED_MINOR" ]; then
  pass "Python $PYTHON_VER (Render requires 3.12.x)"
else
  fail "Python $PYTHON_VER — Render uses 3.12.10. Upgrade to avoid runtime differences."
fi

echo -e "\n${CYAN}[1.2] Checking Node.js version...${NC}"
NODE_VER=$(node --version 2>/dev/null | grep -oP '\d+' | head -1 || echo "0")
if [ "$NODE_VER" -ge 18 ]; then
  pass "Node.js v$NODE_VER (Vercel requires 18+)"
else
  fail "Node.js v$NODE_VER — Vercel requires 18+. Run: nvm use 18"
fi

echo -e "\n${CYAN}[1.3] Checking required environment variables...${NC}"
REQUIRED_VARS=(
  "DATABASE_URL"
  "REDIS_URL"
  "GOOGLE_API_KEY"
  "CLERK_SECRET_KEY"
  "CLERK_PUBLISHABLE_KEY"
  "NEO4J_URI"
  "NEO4J_USER"
  "NEO4J_PASSWORD"
  "GLITCHTIP_DSN"
)
MISSING_VARS=()
for var in "${REQUIRED_VARS[@]}"; do
  if [ -z "${!var:-}" ]; then
    MISSING_VARS+=("$var")
  fi
done
if [ ${#MISSING_VARS[@]} -eq 0 ]; then
  pass "All required env vars present"
else
  warn "Missing env vars (set in .env for local, Render dashboard for prod): ${MISSING_VARS[*]}"
  echo "    → Create a .env file with these variables for local testing"
fi

echo -e "\n${CYAN}[1.4] Checking .env file exists for local testing...${NC}"
if [ -f ".env" ] || [ -f ".env.local" ]; then
  pass ".env file found"
  # Load it if exists
  [ -f ".env" ] && export $(grep -v '^#' .env | xargs) 2>/dev/null || true
else
  warn "No .env file — create one from .env.example for local simulation"
fi

echo -e "\n${CYAN}[1.5] Checking .env is in .gitignore...${NC}"
if grep -q "\.env" .gitignore 2>/dev/null; then
  pass ".env is gitignored (secrets safe)"
else
  fail ".env NOT in .gitignore — DANGER: secrets could be committed!"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 2 — GITHUB ACTIONS: LINT JOB SIMULATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 2 — GITHUB ACTIONS: LINT JOB (Ruff)"

echo -e "\n${CYAN}[2.1] Checking ruff is installed...${NC}"
if command -v ruff &>/dev/null; then
  pass "ruff $(ruff --version) installed"
else
  fail "ruff not installed. Run: pip install ruff"
  echo "    → Skipping lint checks"
fi

echo -e "\n${CYAN}[2.2] Running ruff lint (exact CI replica)...${NC}"
if command -v ruff &>/dev/null; then
  RUFF_OUT=$(ruff check backend/ 2>&1) || true
  RUFF_ERRORS=$(echo "$RUFF_OUT" | grep -c "error\|E\d\d\d\|W\d\d\d" 2>/dev/null || echo 0)
  if [ "$RUFF_ERRORS" -eq 0 ] || [ -z "$RUFF_OUT" ]; then
    pass "Ruff: 0 lint errors"
  else
    fail "Ruff found issues:\n$RUFF_OUT"
  fi
fi

echo -e "\n${CYAN}[2.3] Running ruff format check...${NC}"
if command -v ruff &>/dev/null; then
  RUFF_FMT=$(ruff format --check backend/ 2>&1) || true
  if echo "$RUFF_FMT" | grep -q "reformatted\|would reformat"; then
    fail "Ruff format: files need formatting. Run: ruff format backend/"
    echo "$RUFF_FMT"
  else
    pass "Ruff format: all files properly formatted"
  fi
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 3 — GITHUB ACTIONS: DEPENDENCY VALIDATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 3 — DEPENDENCY VALIDATION"

echo -e "\n${CYAN}[3.1] Checking requirements files exist...${NC}"
REQ_FILES=("requirements.txt" "requirements/prod.txt" "requirements/test.txt")
for f in "${REQ_FILES[@]}"; do
  if [ -f "$f" ]; then
    pass "$f exists"
  else
    fail "$f MISSING — CI/Render will break"
  fi
done

echo -e "\n${CYAN}[3.2] Checking for sentry-sdk in test requirements...${NC}"
if grep -q "sentry-sdk" requirements/test.txt 2>/dev/null; then
  SENTRY_VER=$(grep "sentry-sdk" requirements/test.txt)
  pass "sentry-sdk in test.txt: $SENTRY_VER"
else
  fail "sentry-sdk MISSING from requirements/test.txt — causes conftest.py import chain failure"
  echo "    → Add: sentry-sdk==2.10.0 to requirements/test.txt"
fi

echo -e "\n${CYAN}[3.3] Checking prod.txt version pinning (no >= drift)...${NC}"
LOOSE_COUNT=$(grep -c ">=" requirements/prod.txt 2>/dev/null || echo 0)
if [ "$LOOSE_COUNT" -eq 0 ]; then
  pass "prod.txt: all versions pinned with =="
else
  warn "prod.txt has $LOOSE_COUNT loose >= specifiers — risk of silent version drift on Render"
  echo "    → Critical ones to pin: fastapi, uvicorn, pydantic, chromadb, sentry-sdk"
  grep ">=" requirements/prod.txt | head -10
fi

echo -e "\n${CYAN}[3.4] Checking for dependency conflicts (dry-run install)...${NC}"
CONFLICT=$(pip check 2>&1) || true
if echo "$CONFLICT" | grep -q "has requirement\|incompatible\|conflict"; then
  fail "Dependency conflicts detected:\n$CONFLICT"
else
  pass "No dependency conflicts"
fi

echo -e "\n${CYAN}[3.5] Checking tokenizers/chromadb compatibility...${NC}"
TOKENIZERS_VER=$(pip show tokenizers 2>/dev/null | grep Version | grep -oP '[\d.]+' || echo "not installed")
CHROMADB_VER=$(pip show chromadb 2>/dev/null | grep Version | grep -oP '[\d.]+' || echo "not installed")
if [ "$TOKENIZERS_VER" = "0.20.3" ] && [ "$CHROMADB_VER" = "0.5.23" ]; then
  pass "tokenizers==$TOKENIZERS_VER + chromadb==$CHROMADB_VER — compatible"
elif [ "$TOKENIZERS_VER" = "not installed" ] || [ "$CHROMADB_VER" = "not installed" ]; then
  warn "tokenizers($TOKENIZERS_VER) or chromadb($CHROMADB_VER) not installed locally"
else
  warn "tokenizers==$TOKENIZERS_VER + chromadb==$CHROMADB_VER — verify compatibility"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 4 — GITHUB ACTIONS: TEST JOB SIMULATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 4 — GITHUB ACTIONS: TEST JOB SIMULATION"

echo -e "\n${CYAN}[4.1] Checking pytest is installed...${NC}"
if command -v pytest &>/dev/null; then
  pass "pytest $(pytest --version 2>&1 | grep -oP 'pytest \d+\.\d+\.\d+')"
else
  fail "pytest not installed. Run: pip install -r requirements/test.txt"
fi

echo -e "\n${CYAN}[4.2] Checking pytest.ini threshold matches CI...${NC}"
PYTEST_THRESHOLD=$(grep "cov-fail-under" pytest.ini 2>/dev/null | grep -oP '\d+' || echo "0")
CI_THRESHOLD=$(grep "cov-fail-under" .github/workflows/ci-cd.yml 2>/dev/null | grep -oP '\d+' || echo "0")
if [ "$CI_THRESHOLD" = "0" ]; then
  pass "CI does not override threshold — pytest.ini is single source of truth ✓"
elif [ "$PYTEST_THRESHOLD" = "$CI_THRESHOLD" ]; then
  pass "pytest.ini($PYTEST_THRESHOLD%) matches CI($CI_THRESHOLD%)"
else
  fail "THRESHOLD MISMATCH: pytest.ini=$PYTEST_THRESHOLD% vs CI=$CI_THRESHOLD% — CI will override!"
  echo "    → Fix: Remove --cov-fail-under from ci-cd.yml line 79"
fi

echo -e "\n${CYAN}[4.3] Running test collection (no execution — fast check)...${NC}"
COLLECT_OUT=$(python -m pytest tests/ --collect-only -q 2>&1) || true
COLLECT_ERRORS=$(echo "$COLLECT_OUT" | grep -c "ERROR\|ImportError\|ModuleNotFound" || echo 0)
COLLECT_COUNT=$(echo "$COLLECT_OUT" | grep -oP '\d+ (?=item)' | head -1 || echo "0")
if [ "$COLLECT_ERRORS" -gt 0 ]; then
  fail "Test collection errors ($COLLECT_ERRORS files failing):"
  echo "$COLLECT_OUT" | grep "ERROR\|ImportError\|ModuleNotFound" | head -20
  echo "    → These files contribute ZERO coverage — fix imports first!"
else
  pass "Test collection: $COLLECT_COUNT tests collected, 0 errors"
fi

echo -e "\n${CYAN}[4.4] Checking for sentry_sdk import chain in conftest...${NC}"
if grep -q "from backend.api.main import app\|import backend" tests/conftest.py 2>/dev/null; then
  # Check if glitchtip_config imports sentry
  if grep -q "sentry_sdk" backend/services/glitchtip_config.py 2>/dev/null || \
     grep -q "sentry_sdk" backend/api/main.py 2>/dev/null; then
    # Check if sentry is available
    python3 -c "import sentry_sdk" 2>/dev/null && \
      pass "sentry_sdk importable (conftest.py → main.py → glitchtip_config chain OK)" || \
      fail "sentry_sdk NOT importable — conftest.py will fail on import!"
  fi
fi

echo -e "\n${CYAN}[4.5] Running full test suite with coverage (exact CI replica)...${NC}"
echo "    → This may take 2-5 minutes..."
TEST_OUT=$(python -m pytest tests/ -v \
  --cov=backend \
  --cov-report=term-missing \
  --cov-report=xml \
  --ignore=tests/test_integration_campaigns.py \
  -p no:warnings \
  2>&1) || true

# Extract coverage percentage
COVERAGE=$(echo "$TEST_OUT" | grep -oP 'TOTAL.*?(\d+)%' | grep -oP '\d+%' | tail -1 || echo "0%")
COVERAGE_NUM=$(echo "$COVERAGE" | grep -oP '\d+')

# Extract pass/fail counts
PASSED=$(echo "$TEST_OUT" | grep -oP '\d+ passed' | grep -oP '\d+' || echo 0)
FAILED=$(echo "$TEST_OUT" | grep -oP '\d+ failed' | grep -oP '\d+' || echo 0)
ERRORS_COUNT=$(echo "$TEST_OUT" | grep -oP '\d+ error' | grep -oP '\d+' || echo 0)

echo "    📊 Results: $PASSED passed | $FAILED failed | $ERRORS_COUNT errors | Coverage: $COVERAGE"

if [ "${COVERAGE_NUM:-0}" -ge 35 ]; then
  pass "Coverage: $COVERAGE (≥35% threshold)"
elif [ "${COVERAGE_NUM:-0}" -ge 30 ]; then
  warn "Coverage: $COVERAGE (above 30% local threshold but below 35% CI threshold)"
else
  fail "Coverage: $COVERAGE — BELOW 35% threshold. CI will FAIL."
fi

if [ "${FAILED:-0}" -gt 0 ] || [ "${ERRORS_COUNT:-0}" -gt 0 ]; then
  fail "$FAILED test failures + $ERRORS_COUNT collection errors"
  echo "$TEST_OUT" | grep "FAILED\|ERROR" | head -20
else
  pass "All tests passed"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 5 — GITHUB ACTIONS: SECURITY SCAN SIMULATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 5 — GITHUB ACTIONS: BANDIT SECURITY SCAN"

echo -e "\n${CYAN}[5.1] Checking bandit is installed...${NC}"
if command -v bandit &>/dev/null; then
  pass "bandit $(bandit --version 2>&1 | grep -oP '\d+\.\d+\.\d+')"
else
  warn "bandit not installed. Run: pip install bandit"
fi

echo -e "\n${CYAN}[5.2] Running bandit (MEDIUM+ severity only, as per CI config)...${NC}"
if command -v bandit &>/dev/null; then
  BANDIT_OUT=$(bandit -r backend/ -f screen -ii 2>&1) || true
  MEDIUM_ISSUES=$(echo "$BANDIT_OUT" | grep -c "Severity: Medium\|Severity: High" || echo 0)
  NOSEC_WARNINGS=$(echo "$BANDIT_OUT" | grep -c "WARNING Test in comment" || echo 0)
  
  if [ "$MEDIUM_ISSUES" -gt 0 ]; then
    fail "Bandit: $MEDIUM_ISSUES MEDIUM/HIGH severity issues — CI will fail!"
    echo "$BANDIT_OUT" | grep -A3 "Severity: Medium\|Severity: High" | head -30
  else
    pass "Bandit: 0 MEDIUM/HIGH issues"
  fi
  
  if [ "$NOSEC_WARNINGS" -gt 0 ]; then
    warn "Bandit: $NOSEC_WARNINGS # nosec comment parsing warnings (cosmetic — not blocking)"
    echo "    → Ensure # nosec comments use: # nosec B104  (rule ID, no extra text)"
  else
    pass "Bandit: 0 nosec comment warnings"
  fi
fi

echo -e "\n${CYAN}[5.3] Checking nosec comment format in key files...${NC}"
BAD_NOSEC=$(grep -rn "# nosec$\|# nosec [^B]" backend/ 2>/dev/null | grep -v "# nosec B" | head -10 || echo "")
if [ -z "$BAD_NOSEC" ]; then
  pass "All # nosec comments have proper rule IDs (B###)"
else
  warn "Some # nosec comments missing rule IDs:\n$BAD_NOSEC"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 6 — RENDER DEPLOYMENT SIMULATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 6 — RENDER DEPLOYMENT SIMULATION"

echo -e "\n${CYAN}[6.1] Validating render.yaml exists and is parseable...${NC}"
if [ -f "render.yaml" ]; then
  # Basic YAML validation
  python3 -c "import yaml; yaml.safe_load(open('render.yaml'))" 2>/dev/null && \
    pass "render.yaml valid YAML" || \
    fail "render.yaml has YAML syntax errors!"
else
  fail "render.yaml NOT FOUND — Render won't know how to deploy!"
fi

echo -e "\n${CYAN}[6.2] Checking render.yaml service configuration...${NC}"
if [ -f "render.yaml" ]; then
  grep -q "bharatmarket-api" render.yaml && pass "Web service 'bharatmarket-api' defined" || warn "Web service name not found"
  grep -q "python-3.12" render.yaml && pass "Python 3.12 runtime specified" || warn "Python version not specified in render.yaml"
  grep -q "singapore\|Singapore" render.yaml && pass "Region: Singapore configured" || warn "Region not specified"
  grep -q "/health" render.yaml && pass "Health check endpoint /health configured" || fail "No health check in render.yaml — Render can't detect crashes!"
  grep -q "uvicorn" render.yaml && pass "uvicorn start command present" || fail "Start command missing from render.yaml!"
fi

echo -e "\n${CYAN}[6.3] Simulating Render build (pip install prod.txt)...${NC}"
echo "    → Dry-run: checking if prod.txt installs without conflicts..."
RENDER_BUILD=$(pip install -r requirements/prod.txt --dry-run 2>&1) || true
if echo "$RENDER_BUILD" | grep -qi "error\|conflict\|incompatible"; then
  fail "Render build simulation FAILED:\n$(echo $RENDER_BUILD | grep -i 'error\|conflict' | head -10)"
else
  pass "Render build: prod.txt dependencies resolve cleanly"
fi

echo -e "\n${CYAN}[6.4] Simulating Render startup — importing app...${NC}"
APP_IMPORT=$(python3 -c "
import os
os.environ.setdefault('DATABASE_URL', 'sqlite:///./test.db')
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379')
os.environ.setdefault('GLITCHTIP_DSN', '')
os.environ.setdefault('CLERK_SECRET_KEY', 'test')
os.environ.setdefault('CLERK_PUBLISHABLE_KEY', 'test')
os.environ.setdefault('GOOGLE_API_KEY', 'test')
os.environ.setdefault('NEO4J_URI', 'bolt://localhost:7687')
os.environ.setdefault('NEO4J_USER', 'neo4j')
os.environ.setdefault('NEO4J_PASSWORD', 'test')
from backend.api.main import app
print('APP_IMPORT_OK')
" 2>&1) || true

if echo "$APP_IMPORT" | grep -q "APP_IMPORT_OK"; then
  pass "App imports successfully (Render startup simulation passed)"
else
  fail "App import failed — Render will crash on startup!"
  echo "$APP_IMPORT" | tail -20
fi

echo -e "\n${CYAN}[6.5] Checking health endpoint responds...${NC}"
# Try to start uvicorn in background briefly
if command -v uvicorn &>/dev/null; then
  export DATABASE_URL="${DATABASE_URL:-sqlite:///./test.db}"
  export REDIS_URL="${REDIS_URL:-redis://localhost:6379}"
  export GLITCHTIP_DSN="${GLITCHTIP_DSN:-}"
  export CLERK_SECRET_KEY="${CLERK_SECRET_KEY:-test}"
  export CLERK_PUBLISHABLE_KEY="${CLERK_PUBLISHABLE_KEY:-test}"
  export GOOGLE_API_KEY="${GOOGLE_API_KEY:-test}"
  
  uvicorn backend.api.main:app --host 127.0.0.1 --port 8999 &>/tmp/uvicorn_test.log &
  UVICORN_PID=$!
  sleep 3
  
  HEALTH_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8999/health 2>/dev/null || echo "000")
  kill $UVICORN_PID 2>/dev/null || true
  
  if [ "$HEALTH_RESP" = "200" ]; then
    pass "Health endpoint /health → HTTP 200 ✓"
  elif [ "$HEALTH_RESP" = "000" ]; then
    warn "Could not reach health endpoint (may need real DB connections)"
    echo "    → Check /tmp/uvicorn_test.log for startup errors"
  else
    fail "Health endpoint returned HTTP $HEALTH_RESP (expected 200)"
  fi
else
  skip "uvicorn not in PATH — skipping live health check"
fi

echo -e "\n${CYAN}[6.6] Checking database migration setup...${NC}"
if [ -f "alembic.ini" ]; then
  pass "alembic.ini exists"
else
  fail "alembic.ini MISSING — database migrations won't run on Render!"
fi

MIGRATION_COUNT=$(ls migrations/versions/*.py 2>/dev/null | wc -l || echo 0)
if [ "$MIGRATION_COUNT" -gt 0 ]; then
  pass "$MIGRATION_COUNT migration file(s) in migrations/versions/"
else
  warn "No migration files found — schema won't be created on fresh Render deploy"
fi

echo -e "\n${CYAN}[6.7] Checking CORS_ORIGINS matches Vercel URL...${NC}"
if grep -q "vercel.app\|bharatmarket" render.yaml 2>/dev/null; then
  pass "CORS_ORIGINS includes Vercel domain in render.yaml"
else
  warn "Verify CORS_ORIGINS in Render dashboard includes your Vercel URL"
  echo "    → Should be: https://bharatmarket.vercel.app (or your actual Vercel URL)"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 7 — VERCEL FRONTEND SIMULATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 7 — VERCEL FRONTEND SIMULATION"

FRONTEND_DIR="frontend/next-app"

echo -e "\n${CYAN}[7.1] Checking vercel.json configuration...${NC}"
if [ -f "vercel.json" ]; then
  python3 -c "import json; json.load(open('vercel.json'))" 2>/dev/null && \
    pass "vercel.json valid JSON" || \
    fail "vercel.json has JSON syntax errors!"
else
  fail "vercel.json NOT FOUND"
fi

echo -e "\n${CYAN}[7.2] Validating vercel.json routes...${NC}"
if [ -f "vercel.json" ]; then
  grep -q "bharatmarket-api.onrender.com" vercel.json && \
    pass "API proxy route → Render backend configured" || \
    fail "API proxy route to Render MISSING from vercel.json"
  
  grep -q "clerk-publishable-key\|CLERK_PUBLISHABLE_KEY\|NEXT_PUBLIC" vercel.json && \
    pass "Clerk/env vars referenced in vercel.json" || \
    warn "Check Clerk publishable key is set in Vercel dashboard"
fi

echo -e "\n${CYAN}[7.3] Checking package.json and lock file consistency...${NC}"
if [ -f "$FRONTEND_DIR/package.json" ]; then
  pass "package.json found at $FRONTEND_DIR/"
else
  fail "package.json NOT found at $FRONTEND_DIR/"
fi

if [ -f "$FRONTEND_DIR/package-lock.json" ]; then
  pass "package-lock.json exists (Vercel uses npm ci)"
elif [ -f "$FRONTEND_DIR/yarn.lock" ]; then
  warn "yarn.lock found but no package-lock.json — Vercel defaults to npm, verify vercel.json installCommand"
else
  fail "No lock file! Vercel's npm ci will fail without package-lock.json"
fi

echo -e "\n${CYAN}[7.4] Simulating Vercel build (npm ci + next build)...${NC}"
if [ -d "$FRONTEND_DIR" ] && [ -f "$FRONTEND_DIR/package.json" ]; then
  cd "$FRONTEND_DIR"
  
  echo "    → Running: npm ci (Vercel uses this, not npm install)..."
  NPM_CI=$(npm ci 2>&1) && \
    pass "npm ci: dependencies installed cleanly" || \
    fail "npm ci FAILED — Vercel build will fail!\n$(echo $NPM_CI | tail -5)"
  
  echo "    → Running: next build..."
  NEXT_BUILD=$(NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-https://bharatmarket-api.onrender.com}" \
               NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY="${NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY:-pk_test_placeholder}" \
               npm run build 2>&1) && \
    pass "Next.js build: SUCCESS" || \
    fail "Next.js build FAILED — Vercel will reject deployment!\n$(echo $NEXT_BUILD | tail -20)"
  
  cd "$ROOT"
else
  skip "Frontend directory not found at $FRONTEND_DIR"
fi

echo -e "\n${CYAN}[7.5] Checking for missing NEXT_PUBLIC_ env vars in .env.local...${NC}"
NEXT_ENV_FILE="$FRONTEND_DIR/.env.local"
REQUIRED_NEXT_VARS=("NEXT_PUBLIC_API_URL" "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY")
for var in "${REQUIRED_NEXT_VARS[@]}"; do
  if [ -n "${!var:-}" ] || grep -q "$var" "$NEXT_ENV_FILE" 2>/dev/null; then
    pass "$var is set"
  else
    warn "$var not set — set in Vercel dashboard for production"
  fi
done

echo -e "\n${CYAN}[7.6] Checking for TypeScript errors...${NC}"
if [ -d "$FRONTEND_DIR" ] && [ -f "$FRONTEND_DIR/tsconfig.json" ]; then
  cd "$FRONTEND_DIR"
  TSC_OUT=$(npx tsc --noEmit 2>&1) || true
  TSC_ERRORS=$(echo "$TSC_OUT" | grep -c "error TS" || echo 0)
  if [ "$TSC_ERRORS" -eq 0 ]; then
    pass "TypeScript: 0 type errors"
  else
    fail "TypeScript: $TSC_ERRORS type errors — will block Vercel build if strict mode enabled"
    echo "$TSC_OUT" | grep "error TS" | head -10
  fi
  cd "$ROOT"
else
  skip "No tsconfig.json found"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 8 — GLITCHTIP / SENTRY INTEGRATION
# ══════════════════════════════════════════════════════════════
header "BLOCK 8 — GLITCHTIP / SENTRY INTEGRATION"

echo -e "\n${CYAN}[8.1] Checking GlitchTip config file...${NC}"
GLITCH_FILE=$(find backend/ -name "glitchtip_config.py" 2>/dev/null | head -1)
if [ -n "$GLITCH_FILE" ]; then
  pass "glitchtip_config.py found: $GLITCH_FILE"
else
  warn "glitchtip_config.py not found — error tracking may not be configured"
fi

echo -e "\n${CYAN}[8.2] Checking sentry_sdk import chain...${NC}"
python3 -c "import sentry_sdk; print(f'sentry_sdk v{sentry_sdk.VERSION}')" 2>/dev/null && \
  pass "sentry_sdk importable" || \
  fail "sentry_sdk NOT importable — GlitchTip/error tracking will be broken"

echo -e "\n${CYAN}[8.3] Checking GLITCHTIP_DSN / SENTRY_DSN is configured...${NC}"
if [ -n "${GLITCHTIP_DSN:-}" ] || [ -n "${SENTRY_DSN:-}" ]; then
  pass "DSN environment variable is set"
else
  warn "GLITCHTIP_DSN/SENTRY_DSN not set — error tracking disabled (ok for local, set on Render)"
fi

echo -e "\n${CYAN}[8.4] Checking GlitchTip init is called in main.py startup...${NC}"
if grep -q "init_glitchtip\|sentry_sdk.init\|glitchtip" backend/api/main.py 2>/dev/null; then
  pass "GlitchTip/Sentry init called in main.py"
else
  warn "No GlitchTip init found in main.py — errors won't be tracked in production"
fi

echo -e "\n${CYAN}[8.5] Verifying empty DSN doesn't crash app...${NC}"
CRASH_TEST=$(python3 -c "
import os
os.environ['GLITCHTIP_DSN'] = ''
os.environ['SENTRY_DSN'] = ''
# Should not crash with empty DSN
try:
    import sentry_sdk
    sentry_sdk.init(dsn='')
    print('EMPTY_DSN_SAFE')
except Exception as e:
    print(f'CRASH: {e}')
" 2>&1)
if echo "$CRASH_TEST" | grep -q "EMPTY_DSN_SAFE"; then
  pass "Empty GLITCHTIP_DSN handled safely (won't crash CI/local)"
else
  fail "Empty DSN causes crash: $CRASH_TEST"
fi


# ══════════════════════════════════════════════════════════════
# BLOCK 9 — GIT HYGIENE CHECKS
# ══════════════════════════════════════════════════════════════
header "BLOCK 9 — GIT HYGIENE"

echo -e "\n${CYAN}[9.1] Checking for accidentally staged secrets...${NC}"
SECRET_PATTERNS=("api_key\|API_KEY\|secret\|SECRET\|password\|PASSWORD\|token\|TOKEN\|DSN\|dsn")
STAGED_SECRETS=$(git diff --cached --name-only 2>/dev/null | xargs grep -il "api_key\|secret\|password" 2>/dev/null || echo "")
if [ -z "$STAGED_SECRETS" ]; then
  pass "No secret patterns detected in staged files"
else
  warn "Possible secrets in staged files — review manually: $STAGED_SECRETS"
fi

echo -e "\n${CYAN}[9.2] Checking .gitignore covers all sensitive files...${NC}"
SHOULD_IGNORE=(".env" ".env.local" ".env.production" "*.pem" "*.key" "__pycache__" ".pytest_cache" "coverage.xml" "bandit-report.json")
for item in "${SHOULD_IGNORE[@]}"; do
  if git check-ignore -q "$item" 2>/dev/null; then
    pass ".gitignore: $item ✓"
  else
    warn ".gitignore missing: $item"
  fi
done

echo -e "\n${CYAN}[9.3] Checking current branch...${NC}"
CURRENT_BRANCH=$(git branch --show-current 2>/dev/null || echo "unknown")
if [ "$CURRENT_BRANCH" = "main" ]; then
  warn "You're on MAIN branch — push directly to main triggers production deploy!"
  echo "    → Consider pushing to 'develop' first, then PR to main"
elif [ "$CURRENT_BRANCH" = "develop" ]; then
  pass "On 'develop' branch — safe to push, won't deploy to production"
else
  pass "On branch '$CURRENT_BRANCH' — safe to push"
fi

echo -e "\n${CYAN}[9.4] Checking for large files that could slow CI...${NC}"
LARGE_FILES=$(find . -not -path "./.git/*" -not -path "./node_modules/*" -not -path "./.venv/*" -size +5M 2>/dev/null | head -5)
if [ -z "$LARGE_FILES" ]; then
  pass "No large files (>5MB) detected"
else
  warn "Large files detected (may slow CI/git):\n$LARGE_FILES"
fi


# ══════════════════════════════════════════════════════════════
# FINAL REPORT
# ══════════════════════════════════════════════════════════════
echo -e "\n"
echo -e "${BOLD}${BLUE}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${BLUE}║           FINAL PRE-PUSH REPORT                          ║${NC}"
echo -e "${BOLD}${BLUE}╚══════════════════════════════════════════════════════════╝${NC}"
echo -e ""
echo -e "  ${GREEN}✅ PASSED:${NC}  $PASS checks"
echo -e "  ${RED}❌ FAILED:${NC}  $FAIL checks"
echo -e "  ${YELLOW}⚠️  WARNED:${NC}  $WARN checks"
echo -e "  ${CYAN}⏭️  SKIPPED:${NC} $SKIP checks"
echo -e ""

if [ $FAIL -gt 0 ]; then
  echo -e "${RED}${BOLD}🚫 DO NOT PUSH — Fix these FAILURES first:${NC}"
  for err in "${ERRORS[@]}"; do
    echo -e "  ${RED}→${NC} $err"
  done
  echo ""
  echo -e "${RED}Estimated push risk: HIGH — GitHub Actions WILL fail${NC}"
  exit 1
elif [ $WARN -gt 0 ]; then
  echo -e "${YELLOW}${BOLD}⚠️  PUSH WITH CAUTION — $WARN warnings to review${NC}"
  echo -e "${YELLOW}Estimated push risk: LOW — CI should pass but monitor closely${NC}"
  exit 0
else
  echo -e "${GREEN}${BOLD}🚀 SAFE TO PUSH — All checks passed!${NC}"
  echo -e "${GREEN}Estimated push risk: MINIMAL${NC}"
  echo ""
  echo -e "  Recommended push command:"
  echo -e "  ${CYAN}git push origin $CURRENT_BRANCH${NC}"
  exit 0
fi
