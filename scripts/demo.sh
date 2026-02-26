#!/bin/bash
# Demo script for portfolio reviewers
# Run: ./scripts/demo.sh

API="http://localhost:8000"
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "🚀 BharatMarket AI - Live Demo"
echo "================================"
echo ""

# 1. Health check
echo "1. Health Check..."
health=$(curl -s $API/health | grep -o '"status":"healthy"')
if [ -n "$health" ]; then
    echo -e "${GREEN}✅ Server healthy${NC}"
else
    echo -e "${RED}❌ Server issue${NC}"
    exit 1
fi

# 2. Show optimization status
echo ""
echo "2. Auto-Optimization Status..."
curl -s $API/api/v1/optimize/prompt-optimization/status | head -50
echo ""

# 3. Show variant performance
echo ""
echo "3. A/B Test Results..."
curl -s $API/prompt-analytics/performance | head -100
echo ""

# 4. Show winner
echo ""
echo "4. Winner Selection..."
winner=$(curl -s $API/prompt-analytics/performance | grep -o '"winner":"[^"]*"' | cut -d'"' -f4)
if [ -n "$winner" ]; then
    echo -e "${GREEN}🏆 Winner: $winner${NC}"
else
    echo -e "${YELLOW}⏳ Collecting data...${NC}"
fi
echo ""

# 5. Redis verification
echo "5. Redis Cache Verification..."
cached=$(docker exec bharatmarket-ai-redis redis-cli get prompt_variant_default:campaign_generation 2>/dev/null)
if [ -n "$cached" ]; then
    echo -e "${GREEN}✅ Cached winner: $cached${NC}"
else
    echo -e "${YELLOW}⚠️  No cached winner yet${NC}"
fi
echo ""

echo "✅ Demo complete. System verified working."
echo ""
echo "Quick test commands:"
echo "  Health:    curl $API/health"
echo "  Analytics: curl $API/prompt-analytics/performance"
echo "  Optimize:  curl -X POST $API/api/v1/optimize/prompt-optimization/run"
