# Local Testing Setup (Docker Desktop)
## INDUSTRIAL TESTING - LAYER 1: Functional Only

**Purpose**: Validate correctness, not scale  
**Environment**: Docker Desktop (single node)  
**Goal**: Does the app start? Do health checks pass?

---

## 🎯 3-Layer Testing Strategy (Industrial Standard)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ LAYER 1: LOCAL (Functional)                                                │
│ Environment: Docker Desktop                                                │
│ Scale: 1-2 replicas                                                        │
│ Resources: Minimal (100m CPU, 128Mi RAM)                                    │
│ Goal: Correctness - does it start?                                         │
│ Duration: Every commit                                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│ LAYER 2: STAGING (Integration)                                              │
│ Environment: EKS/GKE (3-5 nodes)                                          │
│ Scale: 10-20 replicas                                                      │
│ Resources: Production-like                                                │
│ Goal: Scaling + HPA behavior + integration tests                            │
│ Duration: Pre-release                                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│ LAYER 3: PRODUCTION (Full Load)                                           │
│ Environment: EKS/GKE (10+ nodes)                                          │
│ Scale: 50-100 replicas                                                    │
│ Resources: Full production                                                  │
│ Goal: Load test (k6/Locust) + latency validation                            │
│ Duration: Festival prep                                                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚠️ Why Docker Desktop ≠ Production

| Aspect | Docker Desktop | Production (EKS) |
|--------|----------------|------------------|
| Nodes | 1 (single) | 3-10+ (distributed) |
| CPU/RAM | 4-8GB limit | 16-64GB per node |
| Storage | HostPath | EBS/GCP Persistent Disk |
| Network | Local only | VPC, Load Balancers |
| Scheduler | Limited | Full Kubernetes scheduler |
| **Result** | Functional test only | Real performance data |

---

## 🚀 Quick Start (Local Testing)

```bash
# 1. Use local overlay (minimal resources)
kubectl apply -k local/

# 2. Verify pod starts
kubectl wait --for=condition=ready pod -l app=bharatmarket-ai-api -n production --timeout=60s

# 3. Test health endpoint
kubectl run test --rm -i --image=curlimages/curl:latest --restart=Never -- curl http://bharatmarket-ai-api:80/health/live

# 4. Check logs
kubectl logs -l app=bharatmarket-ai-api -n production --tail=20
```

---

## 📊 Resource Configuration (Local vs Production)

### Local (Docker Desktop)
```yaml
replicas: 1
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
```

### Production (EKS)
```yaml
replicas: 50
resources:
  requests:
    cpu: "200m"      # 200m = 20% of 1 core (scheduling density)
    memory: "256Mi"  # Baseline for packing
  limits:
    cpu: "1000m"     # Burst to 1 full core
    memory: "2Gi"    # Hard limit
```

---

## 🔍 Industrial Principles Applied

### 1. Requests ≠ Usage
- **Requests**: What scheduler uses for pod placement
- **Usage**: Actual runtime consumption
- **Rule**: Set requests to p50-p70 of actual usage, NOT peak

### 2. Right-Sizing Pattern
```yaml
# WRONG (over-provisioning)
requests: 1000m/2Gi  # Reserves 1 core + 2GB per pod
# Result: 50 pods need 50 cores + 100GB (won't schedule)

# RIGHT (industrial standard)
requests: 200m/256Mi   # Baseline for scheduling
limits: 1000m/2Gi     # Burst capacity
# Result: 5x density, same burst capability
```

### 3. HPA + VPA + Cluster Autoscaler (3-Layer System)

| Layer | Component | Purpose | Speed |
|-------|-----------|---------|-------|
| 1 | HPA | Scale pods (replicas) | Seconds |
| 2 | VPA | Optimize requests | Hours/Days |
| 3 | Cluster Autoscaler | Add/remove nodes | Minutes |

**Critical Rule**: VPA only manages memory (not CPU) to avoid HPA conflict.

---

## 🧪 Test Checklist (Local)

- [ ] Pod reaches `Ready` state
- [ ] Health endpoint returns 200
- [ ] ConfigMap/Secret mounted correctly
- [ ] No CrashLoopBackOff
- [ ] Logs show successful startup
- [ ] ImagePullPolicy: IfNotPresent works

**NOT tested locally**:
- [ ] HPA scaling (needs metrics server + load)
- [ ] VPA recommendations (needs 24h data)
- [ ] Multi-node scheduling (needs real cluster)
- [ ] Production load (needs EKS)

---

## 📝 Summary

**Docker Desktop = Functional Validation Only**

✅ Use for:
- YAML syntax validation
- Container startup testing
- Health check verification
- Local development

❌ Don't use for:
- Performance testing
- HPA/VPA validation
- Multi-node behavior
- Production readiness

**Move to EKS/GKE for real testing.**
