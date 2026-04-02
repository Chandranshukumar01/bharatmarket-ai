# Kubernetes Deployment Guide for BharatMarket AI

## Overview

This directory contains Kubernetes manifests for deploying the BharatMarket AI FastAPI application with PostgreSQL and Redis support, optimized for 10k RPS target.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Ingress/LB                            │
│                     (bharatmarket-ai.local)                   │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│              Service: bharatmarket-ai-api                    │
│                     (ClusterIP:80)                          │
└─────────────────────┬───────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
┌───────▼─────┐ ┌────▼────┐ ┌──────▼──────┐
│   Pod 1     │ │  Pod 2  │ │   Pod N     │  ◄── HPA scales 2-20 pods
│  (API)      │ │  (API)  │ │   (API)     │
└──────┬──────┘ └────┬────┘ └──────┬──────┘
       │             │             │
       └─────────────┴─────────────┘
                │
    ┌───────────┴───────────┐
    │                       │
┌───▼────────┐      ┌───────▼────────┐
│ PostgreSQL │      │     Redis      │
│(StatefulSet)│     │  (Deployment)  │
└────────────┘      └────────────────┘
```

## Prerequisites

1. **Kubernetes Cluster**: v1.24+ (tested on v1.34.1)
2. **kubectl**: Configured to communicate with your cluster
3. **Docker Desktop with Kubernetes** OR **minikube** OR **cloud provider cluster**
4. **Ingress Controller** (nginx recommended): 
   ```bash
   kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/cloud/deploy.yaml
   ```

## Quick Start

### 1. Build Docker Image

```bash
# From project root
docker build -t bharatmarket-ai:latest .

# For minikube, use minikube's Docker daemon
minikube docker-env | Invoke-Expression  # Windows PowerShell
eval $(minikube docker-env)             # Linux/Mac
docker build -t bharatmarket-ai:latest .
```

### 2. Deploy to Kubernetes

```bash
# Navigate to k8s directory
cd k8s

# Apply all manifests
kubectl apply -k .

# Or apply individually
kubectl apply -f secret.yaml
kubectl apply -f configmap.yaml
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
kubectl apply -f hpa.yaml
kubectl apply -f ingress.yaml
```

### 3. Verify Deployment

```bash
# Check all pods
kubectl get pods

# Check services
kubectl get svc

# Check HPA
kubectl get hpa

# Check logs
kubectl logs -l app=bharatmarket-ai-api --tail=50

# Test health endpoint
kubectl port-forward svc/bharatmarket-ai-api 8080:80
# In another terminal:
curl http://localhost:8080/health/ready
```

### 4. Access Application

```bash
# If using Ingress (update /etc/hosts or use nip.io)
echo "127.0.0.1 bharatmarket-ai.local" | sudo tee -a /etc/hosts
curl http://bharatmarket-ai.local/health/ready

# Or use port-forward
kubectl port-forward svc/bharatmarket-ai-api 8000:80
curl http://localhost:8000/health/ready
```

## Configuration

### Secrets

Update `secret.yaml` with your actual credentials:

```yaml
stringData:
  POSTGRES_PASSWORD: "your-secure-password"
  SECRET_KEY: "your-secret-key"
  JWT_SECRET: "your-jwt-secret"
```

Or create via command line:

```bash
kubectl create secret generic bharatmarket-ai-secrets \
  --from-literal=POSTGRES_PASSWORD=change_me \
  --from-literal=SECRET_KEY=your-secret-key \
  --from-literal=JWT_SECRET=your-jwt-secret
```

### ConfigMap

Update `configmap.yaml` for environment-specific settings:

```yaml
data:
  APP_ENV: "production"
  LOG_LEVEL: "INFO"
  ENABLE_CACHE: "true"
```

### Horizontal Pod Autoscaler (HPA)

The HPA is configured for 10k RPS target:

- **Min replicas**: 2 (always maintain HA)
- **Max replicas**: 20 (scale to handle 10k RPS)
- **CPU target**: 70%
- **Memory target**: 80%
- **Scale up**: Aggressive (fast response to load)
- **Scale down**: Conservative (5-minute stabilization)

### Resource Limits

Per pod:
- **CPU**: 500m request, 1000m limit
- **Memory**: 512Mi request, 1Gi limit

For 10k RPS with ~1000 RPS per pod:
- Minimum: 10 pods
- Recommended: 15-20 pods with buffer

## Production Checklist

### Security
- [ ] Update secrets in `secret.yaml` with production values
- [ ] Enable TLS in `ingress.yaml`
- [ ] Configure network policies
- [ ] Enable Pod Security Standards (restricted)
- [ ] Use external secret management (Vault, AWS Secrets Manager)

### Performance
- [ ] Tune HPA thresholds based on actual load testing
- [ ] Configure proper resource limits
- [ ] Enable monitoring (Prometheus/Grafana)
- [ ] Configure distributed tracing
- [ ] Set up log aggregation (ELK/Loki)

### Reliability
- [ ] Configure Pod Disruption Budgets
- [ ] Set up backup for PostgreSQL
- [ ] Configure Redis persistence
- [ ] Enable circuit breakers in application
- [ ] Set up alerting

## Troubleshooting

### Pods not starting

```bash
# Check pod status
kubectl get pods -o wide

# Describe pod for events
kubectl describe pod <pod-name>

# Check logs
kubectl logs <pod-name> --previous
```

### Database connection issues

```bash
# Check PostgreSQL pod
kubectl logs -l app=postgres

# Verify service DNS
kubectl run -it --rm debug --image=busybox:1.28 --restart=Never -- nslookup postgres-service
```

### Redis connection issues

```bash
# Test Redis
kubectl exec -it <redis-pod> -- redis-cli ping
```

### HPA not scaling

```bash
# Check HPA status
kubectl describe hpa bharatmarket-ai-api-hpa

# Check metrics server
kubectl top pods
```

## Monitoring

### Enable Prometheus Monitoring

```bash
# Add monitoring annotations to deployment
kubectl annotate deployment bharatmarket-ai-api \
  prometheus.io/scrape="true" \
  prometheus.io/port="8000" \
  prometheus.io/path="/metrics"
```

### View Metrics

```bash
# Port forward Prometheus
kubectl port-forward svc/prometheus 9090:9090

# Access Grafana
kubectl port-forward svc/grafana 3000:3000
```

## Cleanup

```bash
# Remove all resources
kubectl delete -k .

# Or remove individual resources
kubectl delete -f ingress.yaml
kubectl delete -f hpa.yaml
kubectl delete -f service.yaml
kubectl delete -f deployment.yaml
kubectl delete -f redis.yaml
kubectl delete -f postgres.yaml
kubectl delete -f configmap.yaml
kubectl delete -f secret.yaml

# Delete PVC (WARNING: deletes data)
kubectl delete pvc postgres-storage-postgres-0
```

## Advanced Topics

### PostgreSQL Read Replicas

For true 10k RPS, consider:
- Cloud SQL (GCP)
- Amazon RDS with read replicas
- PostgreSQL operator with Patroni

### Redis Cluster

For high availability:
- Redis Sentinel
- Redis Cluster mode
- AWS ElastiCache

### Blue-Green Deployment

```bash
# Deploy new version
kubectl apply -k . --namespace=blue

# Switch traffic
kubectl patch service bharatmarket-ai-api -p '{"spec":{"selector":{"version":"blue"}}}'
```

## References

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [FastAPI Deployment](https://fastapi.tiangolo.com/deployment/)
- [Horizontal Pod Autoscaler](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [PostgreSQL on Kubernetes](https://github.com/zalando/postgres-operator)

## Support

For issues or questions:
1. Check logs: `kubectl logs <pod-name>`
2. Describe resources: `kubectl describe <resource> <name>`
3. Check events: `kubectl get events --sort-by=.metadata.creationTimestamp`
