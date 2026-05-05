#!/bin/bash
# Kubeadm Single-Node Cluster Setup for BharatMarket AI
# Version: k8s v1.32.x (latest stable)
# OS: Ubuntu 22.04/24.04 LTS or Debian 12

set -e

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  BharatMarket AI - Kubeadm Cluster Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# 1. System Requirements Check
echo "[1/8] Checking system requirements..."
if [ "$(id -u)" != "0" ]; then
   echo "Error: This script must be run as root" 1>&2
   exit 1
fi

# Minimum specs for BharatMarket AI (10k RPS target)
MIN_CPU=4
MIN_RAM=8192  # 8GB in MB
MIN_DISK=20   # GB

CPU=$(nproc)
RAM=$(free -m | awk '/^Mem:/{print $2}')
DISK=$(df -BG / | awk 'NR==2{print $4}' | sed 's/G//')

echo "  CPU: ${CPU} cores (min: ${MIN_CPU})"
echo "  RAM: ${RAM}MB (min: ${MIN_RAM}MB)"
echo "  Disk: ${DISK}GB free (min: ${MIN_DISK}GB)"

if [ "$CPU" -lt "$MIN_CPU" ] || [ "$RAM" -lt "$MIN_RAM" ]; then
    echo "⚠️  Warning: System below recommended specs for 10k RPS"
    echo "   For production: 8+ cores, 16GB+ RAM recommended"
fi

# 2. Disable Swap (Required for Kubernetes)
echo "[2/8] Disabling swap..."
swapoff -a
sed -i '/swap/d' /etc/fstab

# 3. Kernel Module Configuration
echo "[3/8] Configuring kernel modules..."
cat <<EOF | tee /etc/modules-load.d/k8s.conf
overlay
br_netfilter
EOF

modprobe overlay
modprobe br_netfilter

# 4. Sysctl Settings
echo "[4/8] Setting sysctl parameters..."
cat <<EOF | tee /etc/sysctl.d/k8s.conf
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
EOF

sysctl --system

# 5. Install Containerd
echo "[5/8] Installing containerd..."
apt-get update
apt-get install -y ca-certificates curl gnupg lsb-release

# Add Docker's official GPG key
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

# Add the repository
echo \
  "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
  tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update
apt-get install -y containerd.io

# Configure containerd for Kubernetes
mkdir -p /etc/containerd
containerd config default | tee /etc/containerd/config.toml
sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
systemctl restart containerd
systemctl enable containerd

# 6. Install Kubernetes Components
echo "[6/8] Installing Kubernetes v1.32.x components..."
KUBERNETES_VERSION="1.32"

mkdir -p /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/Release.key | \
    gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg

echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] \
    https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/ /" | \
    tee /etc/apt/sources.list.d/kubernetes.list

apt-get update
apt-get install -y kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl

# 7. Initialize Kubernetes Cluster
echo "[7/8] Initializing Kubernetes cluster..."
MASTER_IP=$(hostname -I | awk '{print $1}')
echo "  Master IP detected: $MASTER_IP"

kubeadm init \
    --pod-network-cidr=10.244.0.0/16 \
    --service-cidr=10.96.0.0/12 \
    --apiserver-advertise-address=$MASTER_IP \
    --node-name=$(hostname) \
    --cri-socket=unix:///run/containerd/containerd.sock

# Configure kubectl for root
mkdir -p $HOME/.kube
cp -i /etc/kubernetes/admin.conf $HOME/.kube/config
chown $(id -u):$(id -g) $HOME/.kube/config

# Configure kubectl for regular user (if exists)
if [ -d "/home/$SUDO_USER" ]; then
    USER_HOME="/home/$SUDO_USER"
    mkdir -p $USER_HOME/.kube
    cp -i /etc/kubernetes/admin.conf $USER_HOME/.kube/config
    chown $SUDO_USER:$SUDO_USER $USER_HOME/.kube/config
    echo "  kubectl configured for user: $SUDO_USER"
fi

# 8. Remove Master Taint for Single-Node
echo "[8/8] Configuring single-node scheduling..."
kubectl taint nodes --all node-role.kubernetes.io/control-plane:NoSchedule- || true
kubectl taint nodes --all node-role.kubernetes.io/master:NoSchedule- || true

# Install CNI (Flannel for simplicity)
echo ""
echo "Installing Flannel CNI..."
kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml

# Wait for CNI
echo "Waiting for CNI to be ready..."
sleep 10
kubectl wait --for=condition=ready pod -l app=flannel -n kube-flannel --timeout=120s || true

# Install Metrics Server (required for HPA)
echo "Installing Metrics Server..."
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl patch deployment metrics-server -n kube-system --type='json' -p='[{
    "op": "add",
    "path": "/spec/template/spec/containers/0/args/-",
    "value": "--kubelet-insecure-tls"
}]'

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✅ Cluster Setup Complete!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Cluster Info:"
kubectl cluster-info
echo ""
echo "Nodes:"
kubectl get nodes -o wide
echo ""
echo "Next Steps:"
echo "  1. Deploy BharatMarket AI: cd k8s && kubectl apply -k ."
echo "  2. Verify: kubectl get pods -A"
echo "  3. Access: kubectl port-forward svc/bharatmarket-api-service 8080:80 -n production"
echo ""
echo "Join command (for additional workers):"
kubeadm token create --print-join-command
echo ""
