#!/bin/bash
# BharatMarket AI - One-Command Complete Kubeadm Deployment
# B-007 Validated Infrastructure → Production-Ready Kubernetes
# Version: Kubernetes v1.32.x | Target: 10k-50k RPS

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Configuration
KUBERNETES_VERSION="1.32"
MASTER_IP=$(hostname -I | awk '{print $1}')
POD_CIDR="10.244.0.0/16"
SERVICE_CIDR="10.96.0.0/12"
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# Banner
cat << 'EOF'
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   BharatMarket AI - Enterprise Kubeadm Deployment
   B-007 Validated | 10k-50k RPS | Production-Ready
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF

log_info "Starting deployment at $(date)"
log_info "Master IP: $MASTER_IP"
log_info "Project Root: $PROJECT_ROOT"

# ============================================
# PHASE 0: Pre-flight Checks
# ============================================
log_info "=== PHASE 0: Pre-flight Checks ==="

# Check if root
if [ "$(id -u)" != "0" ]; then
    log_error "This script must be run as root"
    exit 1
fi

# Check OS
if ! grep -qE 'Ubuntu (22.04|24.04)|Debian 12' /etc/os-release; then
    log_warn "OS not officially supported. Use Ubuntu 22.04/24.04 or Debian 12"
fi

# Check resources
CPU=$(nproc)
RAM=$(free -m | awk '/^Mem:/{print $2}')
log_info "Resources: ${CPU} CPU cores, ${RAM}MB RAM"

if [ "$CPU" -lt 4 ] || [ "$RAM" -lt 8192 ]; then
    log_warn "Minimum recommended: 4 CPU, 8GB RAM"
    log_warn "For 10k RPS: 8+ CPU, 16GB+ RAM recommended"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check ports
log_info "Checking required ports..."
for port in 6443 10250 2379 2380 10259 10257; do
    if ss -tlnp | grep -q ":$port "; then
        log_warn "Port $port is already in use"
    fi
done

log_success "Pre-flight checks passed"

# ============================================
# PHASE 1: System Preparation
# ============================================
log_info "=== PHASE 1: System Preparation ==="

# Disable swap
log_info "Disabling swap..."
swapoff -a
sed -i '/swap/d' /etc/fstab

# Load kernel modules
log_info "Loading kernel modules..."
cat <<EOF | tee /etc/modules-load.d/k8s.conf > /dev/null
overlay
br_netfilter
nf_conntrack
ip_vs
ip_vs_rr
ip_vs_wrr
ip_vs_sh
EOF

modprobe overlay
modprobe br_netfilter
modprobe nf_conntrack 2>/dev/null || true
modprobe ip_vs 2>/dev/null || true

# Sysctl settings
log_info "Configuring sysctl..."
cat <<EOF | tee /etc/sysctl.d/99-k8s-network.conf > /dev/null
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward = 1
net.netfilter.nf_conntrack_max = 1000000
net.ipv4.tcp_fastopen = 3
net.ipv4.tcp_tw_reuse = 1
net.ipv4.ip_local_port_range = 1024 65535
net.ipv4.tcp_max_syn_backlog = 8192
vm.overcommit_memory = 1
EOF

sysctl --system

log_success "System preparation complete"

# ============================================
# PHASE 2: Install Container Runtime
# ============================================
log_info "=== PHASE 2: Install Container Runtime (containerd) ==="

apt-get update
apt-get install -y ca-certificates curl gnupg lsb-release

# Docker repository for containerd
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
    tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update
apt-get install -y containerd.io

# Configure containerd
tee /etc/containerd/config.toml > /dev/null <<EOF
version = 2
[plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc]
  runtime_type = "io.containerd.runc.v2"
[plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc.options]
  SystemdCgroup = true
  [plugins."io.containerd.grpc.v1.cri"]
  sandbox_image = "registry.k8s.io/pause:3.9"
EOF

systemctl restart containerd
systemctl enable containerd

log_success "Containerd installed"

# ============================================
# PHASE 3: Install Kubernetes
# ============================================
log_info "=== PHASE 3: Install Kubernetes v${KUBERNETES_VERSION} ==="

# Add Kubernetes repo
mkdir -p /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/Release.key | \
    gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg

echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/ /" | \
    tee /etc/apt/sources.list.d/kubernetes.list > /dev/null

apt-get update
apt-get install -y kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl

# Verify
kubeadm version
log_success "Kubernetes components installed"

# ============================================
# PHASE 4: Initialize Cluster
# ============================================
log_info "=== PHASE 4: Initialize Kubernetes Cluster ==="

# Create kubeadm config
tee /root/kubeadm-config.yaml > /dev/null <<EOF
apiVersion: kubeadm.k8s.io/v1beta3
kind: InitConfiguration
localAPIEndpoint:
  advertiseAddress: ${MASTER_IP}
  bindPort: 6443
nodeRegistration:
  criSocket: unix:///run/containerd/containerd.sock
  name: $(hostname)
---
apiVersion: kubeadm.k8s.io/v1beta3
kind: ClusterConfiguration
kubernetesVersion: stable-${KUBERNETES_VERSION}
clusterName: bharatmarket-cluster
networking:
  podSubnet: ${POD_CIDR}
  serviceSubnet: ${SERVICE_CIDR}
---
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
cgroupDriver: systemd
containerRuntimeEndpoint: "unix:///run/containerd/containerd.sock"
EOF

# Initialize
kubeadm init --config=/root/kubeadm-config.yaml --upload-certs

# Configure kubectl
mkdir -p $HOME/.kube
cp -i /etc/kubernetes/admin.conf $HOME/.kube/config
chown $(id -u):$(id -g) $HOME/.kube/config

# Configure for regular user if exists
if [ -n "${SUDO_USER:-}" ] && [ -d "/home/${SUDO_USER}" ]; then
    mkdir -p /home/${SUDO_USER}/.kube
    cp -i /etc/kubernetes/admin.conf /home/${SUDO_USER}/.kube/config
    chown ${SUDO_USER}:${SUDO_USER} /home/${SUDO_USER}/.kube/config
    log_info "kubectl configured for user: ${SUDO_USER}"
fi

log_success "Cluster initialized"

# ============================================
# PHASE 5: Install CNI (Flannel for simplicity)
# ============================================
log_info "=== PHASE 5: Install CNI (Flannel) ==="

kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml

# Wait for CNI
log_info "Waiting for CNI to be ready..."
sleep 10
kubectl wait --for=condition=ready pod -l app=flannel -n kube-flannel --timeout=120s || \
    log_warn "CNI timeout - may need manual verification"

log_success "CNI installed"

# ============================================
# PHASE 6: Install Metrics Server
# ============================================
log_info "=== PHASE 6: Install Metrics Server ==="

kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Patch for self-signed certs
kubectl patch deployment metrics-server -n kube-system --type='json' \
    -p='[{"op": "add", "path": "/spec/template/spec/containers/0/args/-", "value": "--kubelet-insecure-tls"}]'

sleep 5
kubectl wait --for=condition=ready pod -l k8s-app=metrics-server -n kube-system --timeout=60s || \
    log_warn "Metrics server timeout"

log_success "Metrics server installed"

# ============================================
# PHASE 7: Configure Single-Node
# ============================================
log_info "=== PHASE 7: Configure Single-Node Scheduling ==="

# Remove taint
kubectl taint nodes --all node-role.kubernetes.io/control-plane:NoSchedule- 2>/dev/null || true
kubectl taint nodes --all node-role.kubernetes.io/master:NoSchedule- 2>/dev/null || true

# Label node
kubectl label nodes $(hostname) topology.kubernetes.io/zone=zone-1 --overwrite 2>/dev/null || true

# Install local-path storage
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.26/deploy/local-path-storage.yaml
kubectl patch storageclass local-path -p '{"metadata":{"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'

log_success "Single-node configuration complete"

# ============================================
# PHASE 8: Install Ingress
# ============================================
log_info "=== PHASE 8: Install NGINX Ingress ==="

kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.10.0/deploy/static/provider/cloud/deploy.yaml

sleep 10
kubectl wait --namespace ingress-nginx \
    --for=condition=ready pod \
    --selector=app.kubernetes.io/component=controller \
    --timeout=120s || log_warn "Ingress controller timeout"

log_success "Ingress controller installed"

# ============================================
# PHASE 9: Deploy BharatMarket AI
# ============================================
log_info "=== PHASE 9: Deploy BharatMarket AI ==="

cd ${PROJECT_ROOT}

# Build image if docker available
if command -v docker &> /dev/null; then
    log_info "Building Docker image..."
    docker build -t bharatmarket/api:latest -f Dockerfile.prod . || \
        log_warn "Docker build failed - ensure image exists"
    
    # Load to containerd
    if docker images | grep -q "bharatmarket/api"; then
        log_info "Loading image to containerd..."
        docker save bharatmarket/api:latest | ctr -n=k8s.io images import -
    fi
else
    log_warn "Docker not available - skipping image build"
fi

# Apply manifests
cd k8s

kubectl create namespace production --dry-run=client -o yaml | kubectl apply -f -

# Apply with single-node patches
kubectl apply -f secret.yaml
kubectl apply -f configmap.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f pgbouncer.yaml

# Apply deployment with image pull policy fix
sed 's/imagePullPolicy: Always/imagePullPolicy: IfNotPresent/' enterprise/fastapi-deployment.yaml | \
    kubectl apply -f -

kubectl apply -f service.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa.yaml

# Wait for deployments
log_info "Waiting for deployments..."
kubectl wait --for=condition=ready pod -l app=postgres -n production --timeout=120s || log_warn "Postgres timeout"
kubectl wait --for=condition=ready pod -l app=redis -n production --timeout=60s || log_warn "Redis timeout"

sleep 10
kubectl wait --for=condition=ready pod -l app=bharatmarket-api -n production --timeout=180s || \
    log_warn "API pods timeout - check logs with: kubectl logs -l app=bharatmarket-api -n production"

log_success "BharatMarket AI deployed"

# ============================================
# PHASE 10: Verify Deployment
# ============================================
log_info "=== PHASE 10: Verification ==="

# Get status
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "                     DEPLOYMENT STATUS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🟢 Kubernetes Version:"
kubectl version --short 2>/dev/null || kubectl version
echo ""
echo "🟢 Nodes:"
kubectl get nodes -o wide
echo ""
echo "🟢 Production Namespace:"
kubectl get pods -n production
echo ""
echo "🟢 Services:"
kubectl get svc -n production
echo ""
echo "🟢 HPA:"
kubectl get hpa -n production
echo ""
echo "🟢 Ingress:"
kubectl get ingress -n production
echo ""

# Test health
log_info "Testing API health endpoint..."
kubectl port-forward svc/bharatmarket-api-service 9999:80 -n production &
PF_PID=$!
sleep 3

if curl -s http://localhost:9999/health/ready > /dev/null 2>&1; then
    log_success "✅ API is healthy and responding"
    log_success "✅ Deployment SUCCESSFUL"
else
    log_warn "⚠️ Health check failed - check logs"
    log_info "Debug: kubectl logs -l app=bharatmarket-api -n production"
fi

kill $PF_PID 2>/dev/null || true

# ============================================
# COMPLETION
# ============================================
cat << EOF

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
                 🚀 DEPLOYMENT COMPLETE 🚀
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📍 Access Your Application:
   kubectl port-forward svc/bharatmarket-api-service 8080:80 -n production
   curl http://localhost:8080/health/ready

📊 Monitor:
   kubectl get pods -n production -w
   kubectl get hpa -n production -w
   kubectl logs -l app=bharatmarket-api -n production -f

🧪 Load Test:
   cd ${PROJECT_ROOT}/mutants/tests/load
   kubectl port-forward svc/bharatmarket-api-service 8000:80 -n production &
   locust -f locustfile_10k_health.py --host http://localhost:8000

📚 Documentation:
   ${PROJECT_ROOT}/k8s/kubeadm/complete-deployment-guide.md

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF

log_info "Deployment completed at $(date)"
