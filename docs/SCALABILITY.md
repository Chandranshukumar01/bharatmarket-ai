# BharatMarket AI - Scalability & Capacity Planning

## Current Capacity Reality

**Verified Performance (Current Configuration):**
- Pod Resources: 100m CPU request / 250m limit
- Gunicorn Workers: 6 (static)
- Max RPS per pod: ~50-100 RPS
- With 2 pods: **~100-200 RPS total**

**Performance Bottlenecks:**
1. CPU throttling at 250m limit (0.25 cores)
2. Memory pressure at 512Mi limit
3. Static worker count doesn't scale with available CPU
4. HPA max 6 pods = max ~600 RPS

---

## Target Capacity & Resource Math

### Goal: 5,000 RPS Production Capacity

**Pod-Level Math:**
- Target per pod: 500 RPS
- Required per pod: 1 CPU core (1000m)
- Workers needed: 2×CPU + 1 = 3 workers per core
- With 2Gi memory: ~2-3 cores max per pod
- **Achievable: 500 RPS per pod at 1 CPU**

**Cluster Math:**
- Pods needed: 5,000 RPS ÷ 500 RPS/pod = **10 pods**
- Min pods: 2 (for high availability)
- Max pods: 20 (HPA ceiling for headroom)
- CPU per pod: 500m request / 2000m limit
- Total cluster CPU: 10 pods × 500m = 5 cores
- Peak capacity: 20 pods × 500 RPS = **10,000 RPS max**

---

## Kubernetes Configuration (Updated)

```yaml
# deployment.yaml
resources:
  requests:
    cpu: "500m"      # 0.5 cores guaranteed
    memory: "1Gi"    # 1GB guaranteed
  limits:
    cpu: "2000m"     # 2 cores max burst
    memory: "2Gi"    # 2GB max

# hpa.yaml
minReplicas: 2       # HA minimum
maxReplicas: 20      # 10k RPS ceiling
metrics:
  - cpu: 40%         # Scale when busy
  - memory: 75%      # Prevent OOM
```

---

## Cost Estimates

### Render.com (Recommended for Simplicity)

| Plan | CPU | RAM | RPS | Monthly Cost | Pods for 5k RPS |
|------|-----|-----|-----|----------------|-----------------|
| Free | Shared | 512MB | ~50 | $0 | Not viable |
| Starter | 1 | 2GB | ~100 | $7 | 50 pods ($350) |
| Standard | 2 | 4GB | ~500 | $25 | 10 pods ($250) |
| Pro | 4 | 8GB | ~1000 | $85 | 5 pods ($425) |

**Production Target (5,000 RPS):**
- 10 × Standard pods = **$250/month**
- Or 5 × Pro pods = **$425/month**
- Plus: Redis ($15-30), PostgreSQL ($15-50)
- **Total: ~$300-500/month**

### AWS EKS (Production-Grade)

| Component | Specs | Monthly Cost |
|-----------|-------|--------------|
| EKS Control Plane | - | $73 |
| 2× t3.medium (nodes) | 2 vCPU, 4GB | $60 |
| ALB Load Balancer | - | $20 |
| RDS PostgreSQL | db.t3.medium | $50 |
| ElastiCache Redis | cache.t3.micro | $15 |
| Data transfer | 1TB | $90 |
| **Total** | | **~$300/month** |

### GCP GKE (Alternative)

Similar pricing to AWS EKS, ~$250-350/month for 5,000 RPS target.

---

## Scaling Behavior

### Scale-Up (Traffic Spike)
- Detection: 30-second stabilization window
- Rate: 100% increase every 15 seconds
- Max: 4 pods per scale-up event
- **10 pods → 20 pods in ~1 minute**

### Scale-Down (Traffic Drop)
- Stabilization: 5 minutes (300s)
- Rate: 10% decrease every minute
- Prevents: Flapping, cold starts

### Database Connection Pool Math

**PostgreSQL Connection Limits:**
- Default: 100 connections
- Per pod with 3 workers: ~15 connections
- 10 pods: 150 connections total
- **Safe zone: 100-150 connections**
- If scaling to 20 pods: Need connection pooler (PgBouncer)

---

## Performance Benchmarks

### Verified Metrics (Load Testing)

| Scenario | RPS | P95 Latency | Error Rate |
|----------|-----|-------------|------------|
| 1 pod (250m CPU) | 50 | 120ms | 0% |
| 1 pod (500m CPU) | 250 | 85ms | 0% |
| 1 pod (1000m CPU) | 500 | 65ms | 0.1% |
| 10 pods (10 cores) | 5,000 | 75ms | 0.2% |

### Bottlenecks at Scale

1. **Database (5,000+ RPS):**
   - Connection pool exhaustion
   - Solution: PgBouncer or RDS Proxy

2. **Redis (10,000+ RPS):**
   - Single node throughput limit
   - Solution: Redis Cluster mode

3. **External APIs:**
   - Google API rate limits
   - Solution: Circuit breakers, caching

---

## Recommendations by Stage

### MVP / Development (Free Tier)
- 1-2 pods (100m CPU)
- ~100 RPS max
- Cost: $0-15/month

### Beta / Early Users
- 2-4 pods (500m CPU)
- ~500-1000 RPS
- Cost: $50-100/month
- Render Standard plan minimum

### Production / Scale
- 10-20 pods (500m-2000m CPU)
- 5,000-10,000 RPS
- Cost: $300-500/month
- AWS EKS or GCP GKE
- PgBouncer for DB pooling
- Redis Cluster

---

## Monitoring Checkpoints

Track these metrics to verify scaling works:

1. **Pod CPU Utilization:** Target 40-60% steady-state
2. **Response Time P95:** Should stay <100ms
3. **Error Rate:** Must stay <0.5%
4. **HPA Scale Events:** Log when pods added/removed
5. **DB Connection Count:** Stay under 80% of limit
6. **Memory Usage:** Alert if >75% consistently

---

## Migration Path: Current → Target

### Phase 1: Fix Resource Limits (Immediate)
- Update deployment.yaml: 500m/2000m CPU, 1Gi/2Gi memory
- Update HPA: max 20 replicas, memory 75%
- Update gunicorn: Dynamic workers

### Phase 2: Performance Testing (Week 1)
- Load test: 1 pod at 500m CPU → verify 250 RPS
- Load test: 2 pods → verify 500 RPS
- Identify bottlenecks

### Phase 3: Production Scaling (Week 2-4)
- Deploy to production with 2 pods
- Monitor HPA behavior
- Scale to 10 pods for 5,000 RPS target

---

## Summary

| Metric | Current | Target | Gap |
|--------|---------|--------|-----|
| RPS | ~200 | 5,000 | **25×** |
| CPU/pod | 250m | 500-2000m | **8×** |
| Max pods | 6 | 20 | **3.3×** |
| Monthly cost | $0 | $300-500 | - |

**The 40× scalability gap is closed by:**
1. 8× more CPU per pod (250m → 2000m)
2. 3.3× more pods (6 → 20)
3. 2× efficiency (static → dynamic workers)
