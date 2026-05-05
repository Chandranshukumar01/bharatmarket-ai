# Complete Advanced Kubeadm Deployment Guide
## BharatMarket AI - Single-Node to Production-Ready Cluster

**Version**: Kubernetes v1.32.x (Latest Stable)  
**Target**: 10k-50k RPS capability with enterprise observability  
**Status**: B-007 Validated Infrastructure Ready

---

## 🎯 Executive Summary

This guide deploys your **B-007 validated** BharatMarket AI system onto a single-node kubeadm cluster, then scales to multi-node production. The architecture includes:

- **HPA + VPA**: Autoscaling 2→100 pods based on RPS + CPU
- **OpenTelemetry**: Distributed tracing across all services
- **Prometheus/Grafana**: Full observability stack
- **Chaos Engineering**: Resilience testing with LitmusChaos
- **3-Tier Cache**: L1 (in-mem) → L2 (Redis) → L3 (CDN)

---

## 📋 Prerequisites Check

### Hardware Requirements

| Component | Minimum | Recommended (10k RPS) |
|-----------|---------|----------------------|
| CPU Cores | 4 | 8+ |
| RAM | 8GB | 16GB |
| Disk | 50GB SSD | 100GB NVMe |
| Network | 1Gbps | 10Gbps |

### OS Requirements
- Ubuntu 22.04/24.04 LTS (Primary)
- Debian 12 (Alternative)
- Kernel 5.15+ (for eBPF support)

### Pre-Installation Checklist

```bash
# Verify system
lscpu | grep "CPU(s):"
free -h
df -h /
uname -r  # Should be 5.15+

# Disable swap (REQUIRED)
sudo swapoff -a
sudo sed -i '/swap/d' /etc/fstab

# Check ports (must be free)
# 6443 (API server), 10250 (Kubelet), 2379-2380 (etcd)
# 10259 (kube-scheduler), 10257 (kube-controller-manager)
sudo ss -tlnp | grep -E '6443|10250|2379|2380|10259|10257'
```

---

## 🔧 Phase 1: System Hardening

### 1.1 Kernel Module Configuration

```bash
# Load required modules
cat <<EOF | sudo tee /etc/modules-load.d/k8s.conf
overlay
br_netfilter
nf_conntrack
ip_vs
ip_vs_rr
ip_vs_wrr
ip_vs_sh
EOF

# Load immediately
sudo modprobe overlay
sudo modprobe br_netfilter
sudo modprobe nf_conntrack
sudo modprobe ip_vs
sudo modprobe ip_vs_rr
sudo modprobe ip_vs_wrr
sudo modprobe ip_vs_sh

# Verify
lsmod | grep -E 'overlay|br_netfilter|ip_vs'
```

### 1.2 Sysctl Optimization (Production-Grade)

```bash
# Network performance tuning for high RPS
cat <<EOF | sudo tee /etc/sysctl.d/99-k8s-network.conf
# Bridge networking
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward = 1

# Connection tracking optimization
net.netfilter.nf_conntrack_max = 1000000
net.netfilter.nf_conntrack_tcp_timeout_established = 86400
net.netfilter.nf_conntrack_tcp_timeout_time_wait = 30

# TCP performance tuning
net.ipv4.tcp_fastopen = 3
net.ipv4.tcp_tw_reuse = 1
net.ipv4.ip_local_port_range = 1024 65535
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_max_tw_buckets = 5000
net.ipv4.tcp_fin_timeout = 10
net.ipv4.tcp_keepalive_time = 600
net.ipv4.tcp_keepalive_intvl = 30
net.ipv4.tcp_keepalive_probes = 3

# Memory tuning for containers
vm.overcommit_memory = 1
vm.panic_on_oom = 0
kernel.panic = 10
kernel.panic_on_oops = 1
kernel.keys.root_maxkeys = 1000000
kernel.keys.root_maxbytes = 25000000
EOF

sudo sysctl --system
```

### 1.3 Container Runtime (containerd)

```bash
# Install containerd
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg lsb-release software-properties-common

# Docker repository (for containerd)
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
    sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] \
    https://download.docker.com/linux/ubuntu \
    "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
    sudo tee /etc/apt/sources.list.d/docker.list

sudo apt-get update
sudo apt-get install -y containerd.io

# Configure containerd for Kubernetes (with SystemdCgroup)
sudo mkdir -p /etc/containerd
containerd config default | sudo tee /etc/containerd/config.toml

# Optimize for high-throughput workloads
sudo tee /etc/containerd/config.toml << 'EOF'
version = 2
[plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc]
  runtime_type = "io.containerd.runc.v2"
[plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc.options]
  SystemdCgroup = true
  [plugins."io.containerd.grpc.v1.cri"]
  sandbox_image = "registry.k8s.io/pause:3.9"
  [plugins."io.containerd.grpc.v1.cri".registry]
    [plugins."io.containerd.grpc.v1.cri".registry.mirrors]
      [plugins."io.containerd.grpc.v1.cri".registry.mirrors."docker.io"]
        endpoint = ["https://registry-1.docker.io"]
EOF

sudo systemctl restart containerd
sudo systemctl enable containerd

# Verify
sudo ctr version
```

---

## 🔧 Phase 2: Kubernetes Installation

### 2.1 Kubeadm, Kubelet, Kubectl (v1.32.x)

```bash
KUBERNETES_VERSION="1.32"

# Add Kubernetes repository
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/Release.key | \
    sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg

echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] \
    https://pkgs.k8s.io/core:/stable:/v${KUBERNETES_VERSION}/deb/ /" | \
    sudo tee /etc/apt/sources.list.d/kubernetes.list

sudo apt-get update

# Install specific version for consistency
sudo apt-get install -y kubelet kubeadm kubectl
sudo apt-mark hold kubelet kubeadm kubectl

# Verify versions
kubeadm version
kubectl version --client
```

### 2.2 Initialize Control Plane

```bash
# Get node IP (adjust if multiple interfaces)
MASTER_IP=$(hostname -I | awk '{print $1}')
POD_CIDR="10.244.0.0/16"
SERVICE_CIDR="10.96.0.0/12"

# Create kubeadm config for production tuning
sudo tee /root/kubeadm-config.yaml << EOF
apiVersion: kubeadm.k8s.io/v1beta3
kind: InitConfiguration
localAPIEndpoint:
  advertiseAddress: ${MASTER_IP}
  bindPort: 6443
nodeRegistration:
  criSocket: unix:///run/containerd/containerd.sock
  name: $(hostname)
  kubeletExtraArgs:
    node-ip: ${MASTER_IP}
    eviction-hard: "memory.available<500Mi,nodefs.available<10%"
    eviction-soft: "memory.available<1Gi,nodefs.available<20%"
    eviction-soft-grace-period: "memory.available=1m,nodefs.available=1m"
---
apiVersion: kubeadm.k8s.io/v1beta3
kind: ClusterConfiguration
kubernetesVersion: stable-${KUBERNETES_VERSION}
clusterName: bharatmarket-cluster
controlPlaneEndpoint: ${MASTER_IP}:6443
networking:
  podSubnet: ${POD_CIDR}
  serviceSubnet: ${SERVICE_CIDR}
  dnsDomain: cluster.local
apiServer:
  extraArgs:
    enable-admission-plugins: NodeRestriction,NamespaceLifecycle,LimitRanger,ServiceAccount,DefaultStorageClass,ResourceQuota
    audit-log-path: /var/log/kubernetes/audit.log
    audit-log-maxage: "30"
    audit-log-maxbackup: "10"
    audit-log-maxsize: "100"
    request-timeout: "300s"
    service-node-port-range: "30000-32767"
  timeoutForControlPlane: 4m0s
controllerManager:
  extraArgs:
    node-monitor-grace-period: "40s"
    node-monitor-period: "5s"
    pod-eviction-timeout: "5m0s"
scheduler:
  extraArgs:
    bind-address: "0.0.0.0"
---
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
clusterDNS:
  - "10.96.0.10"
clusterDomain: "cluster.local"
cgroupDriver: systemd
containerRuntimeEndpoint: "unix:///run/containerd/containerd.sock"
evictionHard:
  memory.available: "500Mi"
  nodefs.available: "10%"
evictionSoft:
  memory.available: "1Gi"
  nodefs.available: "20%"
evictionSoftGracePeriod:
  memory.available: "1m0s"
  nodefs.available: "1m0s"
systemReserved:
  cpu: "500m"
  memory: "512Mi"
kubeReserved:
  cpu: "500m"
  memory: "512Mi"
serializeImagePulls: false
registryPullQPS: 10
registryBurst: 20
EOF

# Initialize cluster
sudo kubeadm init --config=/root/kubeadm-config.yaml --upload-certs

# Configure kubectl
mkdir -p $HOME/.kube
sudo cp /etc/kubernetes/admin.conf $HOME/.kube/config
sudo chown $(id -u):$(id -g) $HOME/.kube/config

# Verify control plane
kubectl get nodes
kubectl get pods -n kube-system
```

---

## 🔧 Phase 3: CNI & CoreDNS

### 3.1 Cilium (eBPF-based CNI) - RECOMMENDED for High Performance

```bash
# Install Helm
sudo snap install helm --classic
# Or: curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Add Cilium repo
helm repo add cilium https://helm.cilium.io/
helm repo update

# Install Cilium with eBPF acceleration
helm install cilium cilium/cilium --version 1.15.0 \
  --namespace kube-system \
  --set kubeProxyReplacement=true \
  --set k8sServiceHost=${MASTER_IP} \
  --set k8sServicePort=6443 \
  --set ipam.mode=kubernetes \
  --set hubble.enabled=true \
  --set hubble.relay.enabled=true \
  --set hubble.ui.enabled=true \
  --set prometheus.enabled=true \
  --set operator.prometheus.enabled=true

# Wait for Cilium
kubectl wait --for=condition=ready pod -l k8s-app=cilium -n kube-system --timeout=120s

# Verify Cilium status
kubectl -n kube-system exec ds/cilium -- cilium status

# Enable Hubble for observability
cilium hubble enable --ui
```

**Why Cilium over Flannel:**
- eBPF-based packet processing (kernel-level, no iptables overhead)
- Built-in observability (Hubble)
- Network policies with L7 visibility
- Service mesh capabilities
- 30-40% better performance at high RPS

### 3.2 Alternative: Calico (If Cilium not available)

```bash
# Only if Cilium fails or not preferred
kubectl apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.27.0/manifests/calico.yaml
```

---

## 🔧 Phase 4: Metrics Server (Required for HPA)

```bash
# Install metrics server
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Patch for kubeadm (skip TLS verification for self-signed certs)
kubectl patch deployment metrics-server -n kube-system --type='json' -p='[{
    "op": "add",
    "path": "/spec/template/spec/containers/0/args/-",
    "value": "--kubelet-insecure-tls"
}, {
    "op": "add",
    "path": "/spec/template/spec/containers/0/args/-",
    "value": "--metric-resolution=15s"
}]'

# Wait for metrics server
kubectl wait --for=condition=ready pod -l k8s-app=metrics-server -n kube-system --timeout=60s

# Verify metrics work
kubectl top nodes
kubectl top pods -n kube-system
```

---

## 🔧 Phase 5: Single-Node Scheduling

```bash
# Remove control-plane taint to allow workload scheduling
kubectl taint nodes --all node-role.kubernetes.io/control-plane:NoSchedule-

# Alternative: Keep control-plane taint but add tolerations (more secure)
# kubectl taint nodes $(hostname) node-role.kubernetes.io/control-plane:NoSchedule

# Label node for topology awareness
kubectl label nodes $(hostname) topology.kubernetes.io/zone=zone-1
kubectl label nodes $(hostname) node-type=master

# Verify
kubectl get nodes -o wide --show-labels
```

---

## 🔧 Phase 6: Storage Class (Local for Single-Node)

```bash
# Create local-path provisioner for persistent volumes
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.26/deploy/local-path-storage.yaml

# Set as default
kubectl patch storageclass local-path -p '{"metadata":{"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'

# Verify
kubectl get sc
```

---

## 🔧 Phase 7: Ingress-NGINX

```bash
# Install NGINX Ingress Controller
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.10.0/deploy/static/provider/cloud/deploy.yaml

# Wait for controller
kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=120s

# Get ingress IP (NodePort or LoadBalancer)
kubectl get svc -n ingress-nginx

# Verify
kubectl get pods -n ingress-nginx
```

---

## 🚀 Phase 8: Deploy BharatMarket AI

### 8.1 Build & Load Image

```bash
# Navigate to project
cd /path/to/bharatmarket-ai

# Build production image
docker build -t bharatmarket/api:latest -f Dockerfile.prod .

# Load into containerd (for single-node without registry)
docker save bharatmarket/api:latest | sudo ctr -n=k8s.io images import -

# Verify image
sudo ctr -n=k8s.io images list | grep bharatmarket
```

### 8.2 Apply Kustomized Manifests

```bash
cd k8s

# Create namespace
kubectl create namespace production --dry-run=client -o yaml | kubectl apply -f -

# Apply base manifests
kubectl apply -f secret.yaml
kubectl apply -f configmap.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f pgbouncer.yaml

# Apply enterprise deployment with single-node patches
kubectl apply -k kubeadm/

# Or apply directly with resource adjustments:
sed 's/imagePullPolicy: Always/imagePullPolicy: IfNotPresent/' \
    enterprise/fastapi-deployment.yaml | kubectl apply -f -

kubectl apply -f service.yaml
kubectl apply -f ingress.yaml
kubectl apply -f hpa.yaml
```

### 8.3 Verify Deployment

```bash
# Check all pods
kubectl get pods -n production -o wide

# Check services
kubectl get svc -n production

# Check HPA
kubectl get hpa -n production

# View API logs
kubectl logs -l app=bharatmarket-api -n production --tail=50

# Check database
kubectl logs -l app=postgres -n production --tail=20

# Port forward for testing
kubectl port-forward svc/bharatmarket-api-service 8080:80 -n production &

# Test health endpoint
curl http://localhost:8080/health/ready
curl http://localhost:8080/health/live
```

---

## 📊 Phase 9: Observability Stack

### 9.1 Prometheus + Grafana (kube-prometheus-stack)

```bash
# Add Helm repo
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Create monitoring namespace
kubectl create namespace monitoring

# Install stack with persistence
helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.retention=30d \
  --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=50Gi \
  --set grafana.persistence.enabled=true \
  --set grafana.persistence.size=10Gi \
  --set grafana.adminPassword='admin123' \
  --set alertmanager.enabled=true

# Wait for pods
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=prometheus -n monitoring --timeout=120s

# Port forward Grafana
kubectl port-forward svc/kube-prometheus-stack-grafana 3000:80 -n monitoring &

# Access: http://localhost:3000 (admin/admin123)
```

### 9.2 OpenTelemetry Collector

```bash
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-collector-config
  namespace: monitoring
data:
  config.yaml: |
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318
    
    processors:
      batch:
        timeout: 1s
        send_batch_size: 1024
      resource:
        attributes:
          - key: environment
            value: production
            action: upsert
      memory_limiter:
        limit_mib: 512
        spike_limit_mib: 128
    
    exporters:
      prometheus:
        endpoint: "0.0.0.0:8889"
      otlp/jaeger:
        endpoint: jaeger-collector.monitoring.svc.cluster.local:14250
        tls:
          insecure: true
      logging:
        loglevel: info
    
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch, resource]
          exporters: [otlp/jaeger, logging]
        metrics:
          receivers: [otlp]
          processors: [memory_limiter, batch, resource]
          exporters: [prometheus, logging]
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: monitoring
spec:
  replicas: 1
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
      - name: otel-collector
        image: otel/opentelemetry-collector-contrib:latest
        args:
          - --config=/conf/config.yaml
        ports:
        - containerPort: 4317  # OTLP gRPC
        - containerPort: 4318  # OTLP HTTP
        - containerPort: 8889  # Prometheus exporter
        volumeMounts:
        - name: config
          mountPath: /conf
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
      volumes:
      - name: config
        configMap:
          name: otel-collector-config
---
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: monitoring
spec:
  selector:
    app: otel-collector
  ports:
  - name: otlp-grpc
    port: 4317
    targetPort: 4317
  - name: otlp-http
    port: 4318
    targetPort: 4318
  - name: prometheus
    port: 8889
    targetPort: 8889
EOF

# Deploy Jaeger
kubectl apply -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/crds/jaegertracing.io_jaegers_crd.yaml
kubectl apply -n monitoring -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/service_account.yaml
kubectl apply -n monitoring -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/role.yaml
kubectl apply -n monitoring -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/role_binding.yaml
kubectl apply -n monitoring -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/operator.yaml
```

---

## 🔥 Phase 10: Chaos Engineering (LitmusChaos)

```bash
# Install LitmusChaos
kubectl apply -f https://litmuschaos.github.io/litmus/litmus-operator-v3.0.0.yaml

# Create chaos service account
kubectl apply -f - <<EOF
apiVersion: v1
kind: ServiceAccount
metadata:
  name: litmus-admin
  namespace: production
  labels:
    name: litmus-admin
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: litmus-admin
  namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: litmus-admin
subjects:
- kind: ServiceAccount
  name: litmus-admin
  namespace: production
EOF

# Deploy chaos experiments
kubectl apply -f - <<EOF
apiVersion: litmuschaos.io/v1alpha1
kind: ChaosEngine
metadata:
  name: bharatmarket-chaos
  namespace: production
spec:
  appinfo:
    appns: 'production'
    applabel: 'app=bharatmarket-api'
    appkind: 'deployment'
  annotationCheck: 'true'
  engineState: 'active'
  auxiliaryAppInfo: ''
  experiments:
    - name: pod-delete
      spec:
        components:
          env:
            - name: TOTAL_CHAOS_DURATION
              value: '30'
            - name: CHAOS_INTERVAL
              value: '10'
            - name: FORCE
              value: 'false'
    - name: network-latency
      spec:
        components:
          env:
            - name: TARGET_CONTAINER
              value: 'fastapi'
            - name: NETWORK_INTERFACE
              value: 'eth0'
            - name: LIB_IMAGE
              value: 'litmuschaos/go-runner:latest'
            - name: TC_IMAGE
              value: 'gaiadocker/iproute2'
            - name: NETWORK_LATENCY
              value: '2000'
            - name: TOTAL_CHAOS_DURATION
              value: '60'
EOF
```

---

## 📈 Phase 11: Load Testing & Validation

### 11.1 Deploy Load Generator

```bash
cd /path/to/bharatmarket-ai

# Port forward API
kubectl port-forward svc/bharatmarket-api-service 8000:80 -n production &

# Run Locust load test
pip install locust

cd mutants/tests/load

# 10k RPS test configuration
locust -f locustfile_10k_health.py \
    --host http://localhost:8000 \
    --users 1000 \
    --spawn-rate 100 \
    --run-time 5m \
    --headless \
    --html report_10k_rps.html \
    --logfile locust_10k.log
```

### 11.2 Monitor During Load Test

```bash
# Terminal 1: Watch HPA scaling
kubectl get hpa -n production -w

# Terminal 2: Watch pods
kubectl get pods -n production -w

# Terminal 3: Watch metrics
kubectl top pods -n production

# Terminal 4: API logs
kubectl logs -l app=bharatmarket-api -n production -f | grep -E '(ERROR|WARN|latency|rps)'
```

### 11.3 Verify SLOs

```bash
# Extract metrics from Prometheus
# Target: p95 < 50ms, Error rate < 0.1%

curl -s 'http://localhost:9090/api/v1/query?query=histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))'
curl -s 'http://localhost:9090/api/v1/query?query=rate(http_requests_total{status=~"5.."}[5m])'
```

---

## 🔐 Phase 12: Security Hardening

### 12.1 Pod Security Standards

```bash
# Enforce restricted PSS on production namespace
kubectl label --overwrite ns production \
    pod-security.kubernetes.io/enforce=restricted \
    pod-security.kubernetes.io/enforce-version=latest \
    pod-security.kubernetes.io/audit=restricted \
    pod-security.kubernetes.io/warn=restricted

# Verify
kubectl get ns production --show-labels
```

### 12.2 Network Policies

```bash
kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: bharatmarket-api-netpol
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: bharatmarket-api
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
  - from:
    - namespaceSelector:
        matchLabels:
          name: monitoring
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgres
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - podSelector:
        matchLabels:
          app: redis
    ports:
    - protocol: TCP
      port: 6379
  - to:
    - namespaceSelector: {}
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
EOF
```

---

## 🎯 Final Verification Checklist

```bash
# Run complete verification
echo "=== BharatMarket AI Kubeadm Deployment Verification ==="

echo "[1/10] Kubernetes Version"
kubectl version --short

echo "[2/10] Node Status"
kubectl get nodes -o wide

echo "[3/10] System Pods"
kubectl get pods -n kube-system

echo "[4/10] CNI Status (Cilium)"
kubectl -n kube-system exec ds/cilium -- cilium status || echo "Cilium not installed"

echo "[5/10] Metrics Server"
kubectl top nodes

echo "[6/10] Application Pods"
kubectl get pods -n production

echo "[7/10] Services"
kubectl get svc -n production

echo "[8/10] HPA Status"
kubectl get hpa -n production
kubectl describe hpa bharatmarket-api-hpa -n production | tail -20

echo "[9/10] Ingress"
kubectl get ingress -n production

echo "[10/10] Health Check"
kubectl port-forward svc/bharatmarket-api-service 9999:80 -n production &
sleep 2
curl -s http://localhost:9999/health/ready && echo " ✅ API Ready"
curl -s http://localhost:9999/metrics | head -5 && echo " ✅ Metrics Available"
kill %1

echo "=== Verification Complete ==="
```

---

## 🚀 Scaling to Multi-Node (Production)

When ready to scale beyond single-node:

```bash
# 1. Add control-plane taint back
kubectl taint nodes $(hostname) node-role.kubernetes.io/control-plane:NoSchedule

# 2. Generate join command for workers
kubeadm token create --print-join-command

# 3. On worker nodes, run the join command:
# sudo kubeadm join <master-ip>:6443 --token <token> ...

# 4. Update HPA min replicas
kubectl patch hpa bharatmarket-api-hpa -n production --type='json' \
    -p='[{"op": "replace", "path": "/spec/minReplicas", "value": 4}]'

# 5. Deploy external PostgreSQL (Cloud SQL/RDS)
# Update secret with external DB URL

# 6. Deploy Redis Cluster or ElastiCache

# 7. Configure external LoadBalancer
kubectl patch svc ingress-nginx-controller -n ingress-nginx \
    -p '{"spec":{"type":"LoadBalancer"}}'
```

---

## 📚 References

- [Kubeadm Documentation](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/)
- [Cilium eBPF Guide](https://docs.cilium.io/)
- [kube-prometheus-stack](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
- [LitmusChaos](https://litmuschaos.github.io/)
- [BharatMarket AI Architecture](../README.md)
