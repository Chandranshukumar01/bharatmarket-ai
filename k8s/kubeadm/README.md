# Kubeadm Single-Node Cluster Guide

Complete guide for deploying BharatMarket AI on a single-node kubeadm Kubernetes cluster for development/testing and small production workloads.

## Prerequisites

- Ubuntu 22.04/24.04 LTS or Debian 12
- 4+ CPU cores
- 8GB+ RAM (16GB recommended for 10k RPS testing)
- 20GB+ free disk space
- Root or sudo access

## Quick Start (Automated)

```bash
# 1. Clone/navigate to project
cd /path/to/bharatmarket-ai

# 2. Run setup script (as root)
sudo bash k8s/kubeadm/setup-single-node.sh

# 3. Deploy BharatMarket AI
sudo bash k8s/kubeadm/deploy-bharatmarket.sh

# 4. Verify deployment
kubectl get pods -n production
```

## Manual Setup (Step-by-Step)

### 1. System Preparation

```bash
# Disable swap
sudo swapoff -a
sudo sed -i '/swap/d' /etc/fstab

# Load kernel modules
cat <<EOF | sudo tee /etc/modules-load.d/k8s.conf
overlay
br_netfilter
EOF

sudo modprobe overlay
sudo modprobe br_netfilter

# Configure sysctl
cat <<EOF | sudo tee /etc/sysctl.d/k8s.conf
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
EOF

sudo sysctl --system
```

### 2. Install Containerd

```bash
# Add Docker repository
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
    sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch="$(dpkg --print-architecture)" \
    signed-by=/etc/apt/keyrings/docker.gpg] \
    https://download.docker.com/linux/ubuntu \
    "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
    sudo tee /etc/apt/sources.list.d/docker.list

sudo apt-get update
sudo apt-get install -y containerd.io

# Configure containerd for Kubernetes
sudo mkdir -p /etc/containerd
containerd config default | sudo tee /etc/containerd/config.toml
sudo sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
sudo systemctl restart containerd
sudo systemctl enable containerd
```

### 3. Install Kubernetes v1.32

```bash
# Add Kubernetes repository
KUBERNETES_VERSION="1.32"
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/Release.key | \
    sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg

echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] \
    https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/ /" | \
    sudo tee /etc/apt/sources.list.d/kubernetes.list

sudo apt-get update
sudo apt-get install -y kubelet kubeadm kubectl
sudo apt-mark hold kubelet kubeadm kubectl
```

### 4. Initialize Cluster

```bash
# Get your node's IP
MASTER_IP=$(hostname -I | awk '{print $1}')

# Initialize cluster
sudo kubeadm init \
    --pod-network-cidr=10.244.0.0/16 \
    --service-cidr=10.96.0.0/12 \
    --apiserver-advertise-address=$MASTER_IP

# Configure kubectl
mkdir -p $HOME/.kube
sudo cp -i /etc/kubernetes/admin.conf $HOME/.kube/config
sudo chown $(id -u):$(id -g) $HOME/.kube/config

# Remove master taint for single-node
kubectl taint nodes --all node-role.kubernetes.io/control-plane:NoSchedule-
kubectl taint nodes --all node-role.kubernetes.io/master:NoSchedule-
```

### 5. Install CNI (Flannel)

```bash
kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml

# Wait for CNI
kubectl wait --for=condition=ready pod -l app=flannel -n kube-flannel --timeout=120s
```

### 6. Install Metrics Server (Required for HPA)

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Patch for kubeadm (skip TLS verification)
kubectl patch deployment metrics-server -n kube-system --type='json' -p='[{
    "op": "add",
    "path": "/spec/template/spec/containers/0/args/-",
    "value": "--kubelet-insecure-tls"
}]'
```

### 7. Deploy BharatMarket AI

```bash
cd /path/to/bharatmarket-ai/k8s

# Create namespace
kubectl create namespace production --dry-run=client -o yaml | kubectl apply -f -

# Build and load image
docker build -t bharatmarket/api:latest -f ../Dockerfile.prod ..
docker save bharatmarket/api:latest | sudo ctr -n=k8s.io images import -

# Update image pull policy for local deployment
sed -i 's/imagePullPolicy: Always/imagePullPolicy: IfNotPresent/' enterprise/fastapi-deployment.yaml

# Apply manifests
kubectl apply -f secret.yaml
kubectl apply -f configmap.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f enterprise/fastapi-deployment.yaml
kubectl apply -f service.yaml
kubectl apply -f hpa.yaml
```

## Verification Commands

```bash
# Check cluster status
kubectl cluster-info
kubectl get nodes -o wide

# Check all pods
kubectl get pods -n production

# Check services
kubectl get svc -n production

# Check HPA
kubectl get hpa -n production
kubectl describe hpa bharatmarket-api-hpa -n production

# View logs
kubectl logs -l app=bharatmarket-api -n production --tail=50

# Port forward for local testing
kubectl port-forward svc/bharatmarket-api-service 8080:80 -n production

# Test health endpoint
curl http://localhost:8080/health/ready
```

## Load Testing on Kubeadm Cluster

```bash
# From project root, run Locust against the cluster
kubectl port-forward svc/bharatmarket-api-service 8000:80 -n production &

# Run load test
pip install locust
cd mutants/tests/load
locust -f locustfile_10k_health.py --host http://localhost:8000
```

## Scaling Tests

```bash
# Manual scale
kubectl scale deployment bharatmarket-api --replicas=10 -n production

# Watch HPA autoscale
kubectl get hpa -n production -w

# Generate load and watch pods scale
kubectl get pods -n production -w
```

## Troubleshooting

### Pods stuck in Pending
```bash
# Check node resources
kubectl describe node

# Check for taints
kubectl get nodes -o yaml | grep -A 5 taints
```

### ImagePullBackOff
```bash
# Check if image exists locally
sudo ctr -n=k8s.io images list | grep bharatmarket

# Rebuild and reload
docker build -t bharatmarket/api:latest -f Dockerfile.prod .
docker save bharatmarket/api:latest | sudo ctr -n=k8s.io images import -
```

### HPA not scaling
```bash
# Check metrics server
kubectl get pods -n kube-system | grep metrics-server

# Check metrics availability
kubectl top pods -n production

# Check HPA events
kubectl describe hpa bharatmarket-api-hpa -n production
```

### DNS issues
```bash
# Test DNS
kubectl run -it --rm debug --image=busybox:1.28 --restart=Never -- nslookup kubernetes.default

# Check CoreDNS
kubectl get pods -n kube-system -l k8s-app=kube-dns
```

## Architecture Notes

### Single-Node Considerations

- **No HA**: Single node = single point of failure
- **Resource Limits**: Limited to node capacity
- **Production**: Use multi-node cluster for production

### Resource Allocation for 10k RPS Testing

| Component | Request | Limit | Notes |
|-----------|---------|-------|-------|
| API Pod | 500m CPU, 1Gi | 2000m CPU, 4Gi | 4-20 pods |
| PostgreSQL | 1000m CPU, 2Gi | 2000m CPU, 4Gi | Stateful |
| Redis | 500m CPU, 512Mi | 1000m CPU, 1Gi | Cache layer |
| PgBouncer | 250m CPU, 256Mi | 500m CPU, 512Mi | Pooling |

### Taints and Tolerations

For single-node, we remove the control-plane taint:
```bash
kubectl taint nodes --all node-role.kubernetes.io/control-plane:NoSchedule-
```

This allows workloads to run on the master node.

## Upgrading to Multi-Node

To add worker nodes:

```bash
# On master node, get join token
kubeadm token create --print-join-command

# On worker node, run the output command
sudo kubeadm join <master-ip>:6443 --token <token> \
    --discovery-token-ca-cert-hash sha256:<hash>
```

Then re-apply the control-plane taint:
```bash
kubectl taint nodes <master-node> node-role.kubernetes.io/control-plane:NoSchedule
```

## Cleanup

```bash
# Remove all resources
kubectl delete namespace production

# Reset kubeadm (destroys cluster)
sudo kubeadm reset -f
sudo rm -rf /etc/cni/net.d
sudo rm -rf $HOME/.kube/config
```

## References

- [Kubeadm Documentation](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/)
- [Kubernetes v1.32 Release Notes](https://kubernetes.io/releases/)
- [Flannel CNI](https://github.com/flannel-io/flannel)
- [Metrics Server](https://github.com/kubernetes-sigs/metrics-server)
