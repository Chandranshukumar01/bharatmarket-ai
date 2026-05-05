#!/bin/bash
# Deploy BharatMarket AI to Kubeadm Cluster
# Prerequisites: Kubeadm cluster initialized and kubectl configured

set -e

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Deploying BharatMarket AI to Kubernetes"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check cluster connection
echo "[1/6] Verifying cluster connection..."
if ! kubectl cluster-info &> /dev/null; then
    echo "❌ Error: Cannot connect to Kubernetes cluster"
    echo "   Run: export KUBECONFIG=/etc/kubernetes/admin.conf"
    exit 1
fi
echo "  ✅ Cluster connected"

# Get project root
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$PROJECT_ROOT"

echo "  Project root: $PROJECT_ROOT"

# Build Docker image
echo "[2/6] Building Docker image..."
if command -v docker &> /dev/null; then
    docker build -t bharatmarket/api:latest -f Dockerfile.prod .
    echo "  ✅ Image built locally"
else
    echo "  ⚠️  Docker not available - ensure image exists in registry"
fi

# For single-node kubeadm, load image into containerd if built locally
if docker images | grep -q "bharatmarket/api"; then
    echo "  Loading image into containerd..."
    docker save bharatmarket/api:latest | ctr -n=k8s.io images import -
    echo "  ✅ Image loaded"
fi

# Create namespace
echo "[3/6] Creating namespace..."
kubectl create namespace production --dry-run=client -o yaml | kubectl apply -f -

# Apply configurations
echo "[4/6] Applying Kubernetes manifests..."

# Base manifests
cd k8s

# Update image pull policy for local images
kubectl apply -f secret.yaml
kubectl apply -f configmap.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f pgbouncer.yaml

# Apply enterprise deployment with local image
sed 's/imagePullPolicy: Always/imagePullPolicy: IfNotPresent/' enterprise/fastapi-deployment.yaml | \
    kubectl apply -f -

kubectl apply -f service.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa.yaml

echo "  ✅ Manifests applied"

# Wait for deployments
echo "[5/6] Waiting for deployments to be ready..."
kubectl wait --for=condition=ready pod -l app=postgres -n production --timeout=120s || echo "⚠️ Postgres timeout"
kubectl wait --for=condition=ready pod -l app=redis -n production --timeout=60s || echo "⚠️ Redis timeout"

# Wait for API pods
echo "  Waiting for API pods..."
sleep 5
kubectl wait --for=condition=ready pod -l app=bharatmarket-api -n production --timeout=180s || echo "⚠️ API timeout (may need more time)"

# Verify HPA
echo "[6/6] Verifying HPA configuration..."
echo ""
kubectl get hpa -n production
echo ""

# Port forward for testing
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✅ Deployment Complete!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Quick Test Commands:"
echo "  # Check all pods:"
echo "  kubectl get pods -n production"
echo ""
echo "  # Test health endpoint:"
echo "  kubectl port-forward svc/bharatmarket-api-service 8080:80 -n production"
echo "  curl http://localhost:8080/health/ready"
echo ""
echo "  # View API logs:"
echo "  kubectl logs -l app=bharatmarket-api -n production --tail=50"
echo ""
echo "  # Scale manually:"
echo "  kubectl scale deployment bharatmarket-api --replicas=10 -n production"
echo ""
echo "  # Watch HPA in action:"
echo "  kubectl get hpa -n production -w"
echo ""
echo "Services:"
kubectl get svc -n production
echo ""
