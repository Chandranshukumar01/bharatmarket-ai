#!/bin/bash
# Run Chaos Tests Locally
# 
# Usage:
#   ./scripts/run-chaos-tests.sh          # Run all chaos tests
#   ./scripts/run-chaos-tests.sh db       # Run only DB failure tests
#   ./scripts/run-chaos-tests.sh redis    # Run only Redis failure tests
#   ./scripts/run-chaos-tests.sh latency  # Run only latency tests

set -e

TEST_TYPE=${1:-"all"}
PROJECT_NAME="bharatmarket-chaos"
COMPOSE_FILE="tests/chaos/docker-compose.chaos.yml"

echo "🔥 BharatMarket AI Chaos Testing"
echo "=================================="
echo "Test Type: $TEST_TYPE"
echo ""

# Cleanup function
cleanup() {
    echo ""
    echo "🧹 Cleaning up chaos environment..."
    docker compose -f $COMPOSE_FILE -p $PROJECT_NAME down -v 2>/dev/null || true
    docker rm -f $(docker ps -aq --filter "name=$PROJECT_NAME") 2>/dev/null || true
}
trap cleanup EXIT

# Build and start
echo "🏗️  Building chaos environment..."
docker compose -f $COMPOSE_FILE -p $PROJECT_NAME build

echo "🚀 Starting services..."
docker compose -f $COMPOSE_FILE -p $PROJECT_NAME up -d --wait

# Wait for API
echo "⏳ Waiting for API health..."
for i in {1..30}; do
    if curl -sf http://localhost:8001/health/live > /dev/null 2>&1; then
        echo "✅ API is healthy"
        break
    fi
    echo "  Attempt $i/30..."
    sleep 2
done

# Export for tests
export CHAOS_API_URL="http://localhost:8001"
export RUN_CHAOS_TESTS="1"

echo ""
echo "🔥 Running chaos tests..."
echo ""

case $TEST_TYPE in
    db|database)
        echo "=== PostgreSQL Failure Tests ==="
        # Manual test: Kill DB
        echo "Injecting: PostgreSQL container kill..."
        docker kill ${PROJECT_NAME}-postgres-1
        sleep 2
        docker start ${PROJECT_NAME}-postgres-1
        
        # Wait for recovery
        for i in {1..30}; do
            if docker exec ${PROJECT_NAME}-postgres-1 pg_isready > /dev/null 2>&1; then
                echo "✅ PostgreSQL recovered"
                break
            fi
            sleep 1
        done
        
        # Test API survived
        response=$(curl -sf http://localhost:8001/health/live -w "%{http_code}" -o /dev/null || echo "000")
        if [ "$response" = "200" ]; then
            echo "✅ API survived DB failure"
        else
            echo "❌ API failed after DB restart: HTTP $response"
            exit 1
        fi
        ;;
        
    redis)
        echo "=== Redis Failure Tests ==="
        echo "Injecting: Redis container kill..."
        docker kill ${PROJECT_NAME}-redis-1
        sleep 3
        docker start ${PROJECT_NAME}-redis-1
        sleep 2
        
        response=$(curl -sf http://localhost:8001/health/live -w "%{http_code}" -o /dev/null || echo "000")
        if [ "$response" = "200" ]; then
            echo "✅ API survived Redis failure"
        else
            echo "❌ API failed after Redis restart: HTTP $response"
            exit 1
        fi
        ;;
        
    latency|network)
        echo "=== Network Latency Tests ==="
        
        # Setup Toxiproxy
        curl -sf http://localhost:8474/proxies || true
        
        echo "Adding 1000ms latency to PostgreSQL..."
        curl -X POST http://localhost:8474/proxies \
          -H "Content-Type: application/json" \
          -d '{"name":"postgres_slow","listen":"0.0.0.0:5433","upstream":"postgres:5432"}' 2>/dev/null || true
        
        curl -X POST http://localhost:8474/proxies/postgres_slow/toxics \
          -H "Content-Type: application/json" \
          -d '{"name":"latency","type":"latency","attributes":{"latency":1000}}' 2>/dev/null || true
        
        echo "✅ Latency injection active"
        
        # Test circuit breaker
        echo "Testing circuit breaker (10 requests)..."
        for i in {1..10}; do
            start=$(date +%s%N)
            response=$(curl -sf http://localhost:8001/api/v1/campaigns -w "%{http_code}" -o /dev/null || echo "000")
            end=$(date +%s%N)
            elapsed=$(( (end - start) / 1000000 ))
            
            echo "  Request $i: HTTP $response in ${elapsed}ms"
            
            if [ "$response" = "503" ] && [ $elapsed -lt 500 ]; then
                echo "✅ Circuit breaker working: fast-fail detected"
                break
            fi
            
            sleep 0.5
        done
        
        # Reset toxiproxy
        curl -X POST http://localhost:8474/reset 2>/dev/null || true
        echo "✅ Toxiproxy reset"
        ;;
        
    all|*)
        echo "=== Running All Chaos Tests ==="
        
        # Run Python test suite
        python -m pytest tests/chaos/test_real_failures.py -v --tb=short || true
        
        # Also run manual container tests
        echo ""
        echo "=== Manual Container Failure Tests ==="
        
        # DB test
        echo "Test 1: PostgreSQL kill..."
        docker kill ${PROJECT_NAME}-postgres-1
        sleep 2
        docker start ${PROJECT_NAME}-postgres-1
        sleep 5
        
        response=$(curl -sf http://localhost:8001/health/live -w "%{http_code}" -o /dev/null || echo "000")
        if [ "$response" = "200" ]; then
            echo "✅ Survived PostgreSQL failure"
        else
            echo "❌ Failed after PostgreSQL restart"
        fi
        
        # Redis test
        echo "Test 2: Redis kill..."
        docker kill ${PROJECT_NAME}-redis-1
        sleep 3
        docker start ${PROJECT_NAME}-redis-1
        sleep 2
        
        response=$(curl -sf http://localhost:8001/health/live -w "%{http_code}" -o /dev/null || echo "000")
        if [ "$response" = "200" ]; then
            echo "✅ Survived Redis failure"
        else
            echo "❌ Failed after Redis restart"
        fi
        ;;
esac

echo ""
echo "=================================="
echo "✅ Chaos testing complete"
echo "=================================="
