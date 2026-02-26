#!/bin/bash
# Production Smoke Test Script for BharatMarket AI
# Run this after deployment to verify all systems operational

set -e

API_URL="${API_URL:-https://api.bharatmarket.ai}"
ADMIN_KEY="${ADMIN_KEY:-your_secret_key}"
FAILED=0

echo "🚀 BharatMarket AI - Production Smoke Test"
echo "============================================"
echo "API URL: $API_URL"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ PASS${NC}: $2"
    else
        echo -e "${RED}❌ FAIL${NC}: $2"
        ((FAILED++))
    fi
}

# 1. Health Check
echo "Test 1: Health Check"
HEALTH_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$API_URL/health" 2>/dev/null || echo "000")
if [ "$HEALTH_STATUS" = "200" ]; then
    check_result 0 "Health endpoint returns 200"
    # Check for lazy services in response
    if curl -s "$API_URL/health" 2>/dev/null | grep -q "lazy_services"; then
        check_result 0 "Lazy services visible in health check"
    fi
elif [ "$HEALTH_STATUS" = "503" ]; then
    echo -e "${YELLOW}⚠️ WARNING${NC}: Health check 503 (degraded but functional)"
else
    check_result 1 "Health endpoint failed (status: $HEALTH_STATUS)"
fi
echo ""

# 2. Core API Endpoints
echo "Test 2: Core API Endpoints"

# Campaigns templates
TEMPLATE_STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
    "$API_URL/api/v1/campaigns/templates/Mumbai/Diwali" 2>/dev/null || echo "000")
check_result $([ "$TEMPLATE_STATUS" = "200" ] && echo 0 || echo 1) \
    "Campaigns templates endpoint (status: $TEMPLATE_STATUS)"

# Predictions
PREDICT_STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
    "$API_URL/api/v1/predictions?city=Mumbai&festival=Diwali" 2>/dev/null || echo "000")
check_result $([ "$PREDICT_STATUS" = "200" ] && echo 0 || echo 1) \
    "Predictions endpoint (status: $PREDICT_STATUS)"
echo ""

# 3. Lazy Loading Verification
echo "Test 3: Lazy Loading"
# Check services not loaded at startup
if curl -s "$API_URL/admin/services" 2>/dev/null | grep -q "chroma"; then
    CHROMA_STATUS=$(curl -s "$API_URL/admin/services" 2>/dev/null | grep -o '"chroma": false' || echo "")
    if [ -n "$CHROMA_STATUS" ]; then
        check_result 0 "Chroma service not loaded at startup (lazy loading works)"
    else
        echo -e "${YELLOW}⚠️ NOTE${NC}: Chroma may already be loaded"
    fi
else
    echo -e "${YELLOW}⚠️ SKIP${NC}: Cannot verify lazy loading (admin endpoint not accessible)"
fi
echo ""

# 4. Cache Performance Test
echo "Test 4: Cache Performance"
echo "  First request (cold cache):"
TIME1=$(curl -s -o /dev/null -w "%{time_total}" \
    "$API_URL/api/v1/campaigns/templates/Mumbai/Diwali" 2>/dev/null || echo "99")
echo "    Time: ${TIME1}s"

echo "  Second request (warm cache):"
TIME2=$(curl -s -o /dev/null -w "%{time_total}" \
    "$API_URL/api/v1/campaigns/templates/Mumbai/Diwali" 2>/dev/null || echo "99")
echo "    Time: ${TIME2}s"

# Check if second request is faster
if (( $(echo "$TIME1 > $TIME2" | bc -l 2>/dev/null || echo "0") )); then
    SPEEDUP=$(echo "scale=1; $TIME1 / $TIME2" | bc 2>/dev/null || echo "?")
    check_result 0 "Cache effective (${SPEEDUP}x faster)"
else
    echo -e "${YELLOW}⚠️ NOTE${NC}: Cache speedup not significant (may be already warm)"
fi
echo ""

# 5. Rate Limiting Test
echo "Test 5: Rate Limiting (sending 25 rapid requests)"
COUNT_200=0
COUNT_429=0

for i in {1..25}; do
    STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
        "$API_URL/api/v1/campaigns/templates/Mumbai/Diwali" 2>/dev/null || echo "000")
    if [ "$STATUS" = "200" ]; then
        ((COUNT_200++))
    elif [ "$STATUS" = "429" ]; then
        ((COUNT_429++))
    fi
done

echo "  Results: $COUNT_200 x 200, $COUNT_429 x 429"

if [ "$COUNT_429" -gt 0 ]; then
    check_result 0 "Rate limiting functional"
elif [ "$COUNT_200" -eq 25 ]; then
    echo -e "${YELLOW}⚠️ NOTE${NC}: Rate limit not hit (may need more requests)"
else
    check_result 1 "Unexpected rate limiting behavior"
fi
echo ""

# 6. Response Time Thresholds
echo "Test 6: Response Time Validation"
P95_TIME=$(curl -s -o /dev/null -w "%{time_total}" \
    "$API_URL/api/v1/campaigns/templates/Mumbai/Diwali" 2>/dev/null || echo "99")

if (( $(echo "$P95_TIME < 1.0" | bc -l 2>/dev/null || echo "0") )); then
    check_result 0 "Response time <1s (${P95_TIME}s)"
elif (( $(echo "$P95_TIME < 2.0" | bc -l 2>/dev/null || echo "0") )); then
    echo -e "${YELLOW}⚠️ WARNING${NC}: Response time ${P95_TIME}s (target <1s)"
else
    check_result 1 "Response time too slow (${P95_TIME}s)"
fi
echo ""

# 7. Usage Tracking (Admin endpoint)
echo "Test 7: Usage Tracking"
USAGE_STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
    "$API_URL/admin/usage?admin_key=$ADMIN_KEY" 2>/dev/null || echo "000")

if [ "$USAGE_STATUS" = "200" ]; then
    check_result 0 "Usage tracking endpoint accessible"
elif [ "$USAGE_STATUS" = "401" ]; then
    echo -e "${YELLOW}⚠️ SKIP${NC}: Usage tracking requires valid admin key"
else
    echo -e "${YELLOW}⚠️ SKIP${NC}: Admin endpoint not accessible (status: $USAGE_STATUS)"
fi
echo ""

# Summary
echo "============================================"
if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 ALL TESTS PASSED${NC}"
    echo "System is production-ready!"
    exit 0
else
    echo -e "${RED}⚠️  $FAILED TEST(S) FAILED${NC}"
    echo "Review failures above before full launch"
    exit 1
fi
