#!/bin/bash
# P1 Closure Validation Script
# Usage: bash validate-deployment.sh

set -e

echo "═══════════════════════════════════════════════════════════════"
echo "  BharatMarket AI - P1 Closure Validation"
echo "═══════════════════════════════════════════════════════════════"

NAMESPACE="production"
FAILURES=0

# ─────────────────────────────────────────────────────────────────
# CHECK 1: YAML Validity
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 1: YAML Validity"
if kubectl apply --dry-run=client -k . 2>/dev/null; then
    echo "  ✅ YAML syntax valid"
else
    echo "  ❌ YAML syntax errors detected"
    kubectl apply --dry-run=client -k . || true
    FAILURES=$((FAILURES + 1))
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 2: Secret Structure
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 2: Secret Structure"
if kubectl get secret bharatmarket-ai-secrets -n $NAMESPACE -o yaml 2>/dev/null | grep -q "POSTGRES_PASSWORD"; then
    echo "  ✅ Secret has required keys"
else
    echo "  ⚠️  Secret missing or incomplete (expected on fresh deploy)"
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 3: Redis Cluster Initialization
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 3: Redis Cluster Status"
if kubectl get job redis-cluster-init -n $NAMESPACE 2>/dev/null; then
    echo "  📋 Init job exists"
    STATUS=$(kubectl get job redis-cluster-init -n $NAMESPACE -o jsonpath='{.status.conditions[0].type}' 2>/dev/null || echo "Unknown")
    if [ "$STATUS" = "Complete" ]; then
        echo "  ✅ Redis init job completed"
    else
        echo "  ⚠️  Redis init job status: $STATUS"
        echo "     Check: kubectl logs job/redis-cluster-init -n $NAMESPACE"
    fi
else
    echo "  ⚠️  Redis init job not found (needs deployment)"
fi

# Check Redis pods are running
READY_REDIS=$(kubectl get pods -n $NAMESPACE -l app=redis-cluster --field-selector=status.phase=Running --no-headers 2>/dev/null | wc -l)
if [ "$READY_REDIS" -ge 3 ]; then
    echo "  ✅ All 3 Redis pods running"
else
    echo "  ⚠️  Only $READY_REDIS/3 Redis pods ready"
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 4: PgBouncer Readiness
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 4: PgBouncer Health"
if kubectl get pods -n $NAMESPACE -l app=pgbouncer --field-selector=status.phase=Running 2>/dev/null | grep -q "Running"; then
    echo "  ✅ PgBouncer pods running"
    # Check readiness
    NOT_READY=$(kubectl get pods -n $NAMESPACE -l app=pgbouncer -o jsonpath='{.items[*].status.containerStatuses[*].ready}' 2>/dev/null | grep -o "false" | wc -l)
    if [ "$NOT_READY" -eq 0 ]; then
        echo "  ✅ PgBouncer ready for traffic"
    else
        echo "  ❌ $NOT_READY PgBouncer pod(s) not ready"
        FAILURES=$((FAILURES + 1))
    fi
else
    echo "  ⚠️  PgBouncer not running (expected on fresh deploy)"
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 5: HPA Metrics Adapter
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 5: Custom Metrics API"
if kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1 2>/dev/null | grep -q "resources"; then
    echo "  ✅ Custom metrics API available"
    
    # Check specific metrics
    if kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1/namespaces/$NAMESPACE/pods/*/http_requests_per_second 2>/dev/null | grep -q "value"; then
        echo "  ✅ http_requests_per_second metric available"
    else
        echo "  ⚠️  http_requests_per_second metric not yet collected (needs pods + traffic)"
    fi
else
    echo "  ❌ Custom metrics API NOT available"
    echo "     Install: helm install prometheus-adapter prometheus-community/prometheus-adapter ..."
    FAILURES=$((FAILURES + 1))
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 6: PostgreSQL HA Status
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 6: PostgreSQL HA"
PG_REPLICAS=$(kubectl get statefulset postgres -n $NAMESPACE -o jsonpath='{.spec.replicas}' 2>/dev/null || echo "0")
if [ "$PG_REPLICAS" -eq 1 ]; then
    echo "  ❌ PostgreSQL is SINGLE replica (SPOF)"
    echo "     Action: Deploy CloudNativePG or switch to managed RDS"
    FAILURES=$((FAILURES + 1))
elif [ "$PG_REPLICAS" -gt 1 ]; then
    echo "  ✅ PostgreSQL has $PG_REPLICAS replicas"
else
    echo "  ⚠️  PostgreSQL statefulset not found (expected on fresh deploy)"
fi

# ─────────────────────────────────────────────────────────────────
# CHECK 7: Service Endpoints
# ─────────────────────────────────────────────────────────────────
echo -e "\n🔍 CHECK 7: Service Endpoints"
API_ENDPOINTS=$(kubectl get endpoints bharatmarket-ai-api -n $NAMESPACE -o jsonpath='{.subsets[*].addresses[*].ip}' 2>/dev/null | wc -w)
if [ "$API_ENDPOINTS" -gt 0 ]; then
    echo "  ✅ API service has $API_ENDPOINTS endpoint(s)"
else
    echo "  ⚠️  API service has no endpoints (pods may not be ready)"
fi

# ─────────────────────────────────────────────────────────────────
# FINAL VERDICT
# ─────────────────────────────────────────────────────────────────
echo -e "\n═══════════════════════════════════════════════════════════════"
echo "  FINAL VERDICT"
echo "═══════════════════════════════════════════════════════════════"

if [ $FAILURES -eq 0 ]; then
    echo -e "\n🟢 GO for Staging Deployment"
    echo "   All critical checks passed. System will start successfully."
    exit 0
else
    echo -e "\n🟡 CONDITIONAL GO for Staging"
    echo "   System will start but has production blockers."
    echo "   ⚠️  $FAILURES critical issue(s) require attention before production"
    echo -e "\n🔴 NO-GO for Production until:"
    echo "   1. PostgreSQL HA (multi-replica or managed)"
    echo "   2. HPA custom metrics adapter verified"
    exit 1
fi
