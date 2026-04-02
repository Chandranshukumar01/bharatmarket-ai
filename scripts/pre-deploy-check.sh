#!/bin/bash
# pre-deploy-check.sh - Pre-deployment verification script
#
# Usage: ./scripts/pre-deploy-check.sh

set -e

echo "🔍 Running pre-deployment checks..."
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

FAILED=0

# Check 1: Python version
echo "1️⃣  Checking Python version..."
python_version=$(py -3.12 --version 2>&1 || echo "not found")
if [[ $python_version == *"Python 3.12"* ]]; then
    echo -e "${GREEN}✓${NC} Python 3.12 detected"
else
    echo -e "${RED}✗${NC} Python 3.12 not found ($python_version)"
    FAILED=1
fi

# Check 2: Dependencies installed
echo ""
echo "2️⃣  Checking dependencies..."
if py -3.12 -c "import fastapi" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Dependencies installed"
else
    echo -e "${RED}✗${NC} Dependencies not installed - run: pip install -r requirements.txt"
    FAILED=1
fi

# Check 3: Environment variables
echo ""
echo "3️⃣  Checking environment variables..."
REQUIRED_VARS=("DATABASE_URL" "REDIS_URL" "CLERK_SECRET_KEY")
for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo -e "${YELLOW}⚠${NC} $var not set"
    else
        echo -e "${GREEN}✓${NC} $var is set"
    fi
done

# Check 4: Database connectivity
echo ""
echo "4️⃣  Checking database connectivity..."
if py -3.12 -c "
import asyncio
from backend.db.session import engine
from sqlalchemy import text

async def check():
    try:
        async with engine.connect() as conn:
            await conn.execute(text('SELECT 1'))
        return True
    except Exception as e:
        print(f'Error: {e}')
        return False

result = asyncio.run(check())
exit(0 if result else 1)
" 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Database connection OK"
else
    echo -e "${RED}✗${NC} Cannot connect to database"
    FAILED=1
fi

# Check 5: Migrations up to date
echo ""
echo "5️⃣  Checking migrations..."
if py -3.12 -m alembic current >/dev/null 2>&1; then
    echo -e "${GREEN}✓${NC} Migrations accessible"
else
    echo -e "${YELLOW}⚠${NC} Could not check migrations"
fi

# Check 6: Tests pass (quick smoke test)
echo ""
echo "6️⃣  Running smoke tests..."
if py -3.12 -m pytest tests/test_health.py -x --tb=line -q 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Smoke tests passed"
else
    echo -e "${RED}✗${NC} Smoke tests failed"
    FAILED=1
fi

# Check 7: Security scan (Bandit)
echo ""
echo "7️⃣  Running security scan..."
if bandit -r backend/ -f screen -ii -ll 2>/dev/null | grep -q "No issues identified"; then
    echo -e "${GREEN}✓${NC} No high-severity security issues"
else
    echo -e "${YELLOW}⚠${NC} Security issues found - review required"
fi

# Check 8: Linting
echo ""
echo "8️⃣  Running lint checks..."
if ruff check backend/ --output-format=line 2>/dev/null; then
    echo -e "${GREEN}✓${NC} No linting errors"
else
    echo -e "${YELLOW}⚠${NC} Linting issues found"
fi

# Summary
echo ""
echo "================================"
if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}✅ ALL CHECKS PASSED${NC}"
    echo "Ready for deployment!"
    exit 0
else
    echo -e "${RED}❌ SOME CHECKS FAILED${NC}"
    echo "Fix issues before deploying"
    exit 1
fi
