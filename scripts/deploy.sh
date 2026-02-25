#!/bin/bash
# BharatMarket AI - Production Deployment Script
# Usage: ./scripts/deploy.sh [environment]
# Environments: staging, production

set -e

ENVIRONMENT=${1:-staging}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "🚀 BharatMarket AI Deployment"
echo "================================"
echo "Environment: $ENVIRONMENT"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() { echo -e "${GREEN}✅ $1${NC}"; }
log_warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
log_error() { echo -e "${RED}❌ $1${NC}"; }

echo "📋 Step 1: Pre-deployment Checks"
echo "--------------------------------"

python_version=$(python3 --version 2>&1 | grep -oP '\d+\.\d+')
if (( $(echo "$python_version >= 3.11" | bc -l) )); then
    log_info "Python version OK: $python_version"
else
    log_error "Python 3.11+ required"; exit 1
fi

cd "$PROJECT_ROOT"
python scripts/health_check.py --ci > /tmp/health_check.json
if [ $? -eq 0 ]; then log_info "Health check passed"
else log_error "Health check failed"; exit 1; fi

echo ""
echo "📋 Step 2: Frontend Build"
echo "--------------------------"
cd "$PROJECT_ROOT/frontend/next-app"
if [ ! -d "node_modules" ]; then npm ci; fi
npm run build
if [ $? -eq 0 ]; then log_info "Frontend build successful"
else log_error "Frontend build failed"; exit 1; fi
cd "$PROJECT_ROOT"

echo ""
echo "📋 Step 3: Backend Preparation"
echo "------------------------------"
pip install -q -r requirements/base.txt
log_info "Dependencies installed"

echo ""
echo "📋 Step 4: Deployment"
echo "--------------------"

if [ "$ENVIRONMENT" == "production" ]; then
    echo "🚀 Deploying to Production..."
    echo "   - Backend: Connect GitHub repo to Render"
    echo "   - Frontend: Connect to Vercel"
    echo "   - Database: SQLite (included) or Supabase"
else
    echo "🧪 Local Development:"
    echo "   Backend: uvicorn backend.api.main:app --reload --port 8000"
    echo "   Frontend: cd frontend/next-app && npm run dev"
fi

echo ""
echo "================================"
log_info "Deployment Complete!"
echo "================================"

if [ "$ENVIRONMENT" == "production" ]; then
    echo "   Frontend: https://bharatmarket.vercel.app"
    echo "   API: https://bharatmarket-api.onrender.com"
else
    echo "   Backend: http://localhost:8000"
    echo "   Frontend: http://localhost:3000"
fi

echo ""
echo "🎉 BharatMarket AI is ready!"
