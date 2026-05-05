#!/bin/bash
# run_load_test.sh
# Automates the execution of Phase 2C load testing

echo "🚀 Starting BharatMarket AI Phase 2C Distributed Load Test"
echo "--------------------------------------------------------"
echo "Spinning up Locust Distributed Cluster (1 Master, 5 Workers)..."

docker compose -f docker-compose.locust.yml up -d

echo ""
echo "✅ Locust Cluster running!"
echo "Master UI available at: http://localhost:8089"
echo ""
echo "📊 HOW TO RUN SCENARIO A (NORMAL MODE):"
echo "1. Go to http://localhost:8089"
echo "2. The Staged Ramp Shape is active automatically."
echo "3. Watch the 'p95 latency' and 'Failures' metrics to find the bend point."
echo ""
echo "🔥 HOW TO RUN SCENARIO B (DEGRADED MODE):"
echo "1. Stop Redis: docker stop bharatmarket-redis"
echo "2. Restart the load test in the Locust UI"
echo "3. Watch the DB latency spike vs successful degraded responses"
echo ""
echo "To shut down the load test cluster:"
echo "docker compose -f docker-compose.locust.yml down"
echo "--------------------------------------------------------"
