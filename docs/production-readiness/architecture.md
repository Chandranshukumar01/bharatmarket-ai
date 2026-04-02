# Architecture & Dependencies Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Architecture & Dependencies Production Readiness Assessment

**Purpose**: This document defines the system architecture, third-party dependencies, scaling strategies, and disaster recovery procedures required for production deployment at scale.

**Scope**:
- System context and component diagrams
- Third-party service inventory and SLAs
- Versioning and compatibility matrix
- Horizontal/vertical scaling strategy
- Kubernetes deployment architecture
- Disaster recovery and RPO/RTO targets
- Dependency failure modes and mitigations

**Operational Use**:
- Architecture review board documentation
- Capacity planning reference
- Incident response dependency mapping
- Vendor management and SLA tracking

---

## 2. System Context Diagram

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              EXTERNAL USERS                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │    Web       │  │   Mobile     │  │   API        │  │  External    │       │
│  │   Browser    │  │   (Future)   │  │   Clients    │  │   Webhooks   │       │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘       │
└─────────┼─────────────────┼─────────────────┼─────────────────┼────────────────┘
          │                 │                 │                 │
          └─────────────────┴─────────────────┴─────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │   CLOUDFLARE      │
                    │  (CDN + WAF + DNS) │
                    └─────────┬─────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
┌─────────▼─────────┐ ┌───────▼────────┐ ┌───────▼────────┐
│     VERCEL        │ │     RENDER     │ │  EXTERNAL      │
│   (Next.js App)   │ │  (FastAPI API) │ │   SERVICES     │
│  ┌─────────────┐  │ ┌──────────────┐ │ ┌──────────────┐ │
│  │  Frontend   │  │ │   Backend    │ │ │   Clerk      │ │
│  │  React 19   │  │ │  FastAPI     │◀┼─┼─┼   Auth       │ │
│  │  Tailwind   │  │ │  Python 3.12 │ │ │ │   (JWT)      │ │
│  └─────────────┘  │ └──────────────┘ │ └──────────────┘ │
└───────────────────┘ └───────┬────────┘ └──────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
┌─────────▼─────────┐ ┌───────▼────────┐ ┌───────▼────────┐
│   DATA LAYER      │ │     CACHE      │ │     SEARCH     │
│ ┌───────────────┐ │ ┌──────────────┐ │ ┌──────────────┐ │
│ │  PostgreSQL   │ │ │    Redis     │ │ │   ChromaDB   │ │
│ │  (Primary DB) │ │ │    L2 Cache  │ │ │   (Vectors)  │ │
│ └───────────────┘ │ └──────────────┘ │ └──────────────┘ │
│ ┌───────────────┐ │ ┌──────────────┐ │                 │
│ │    Neo4j      │ │ │   SQLite     │ │                 │
│ │  (Graph/Attr) │ │ │    L3 Cache  │ │                 │
│ └───────────────┘ │ └──────────────┘ │                 │
└───────────────────┘ └────────────────┘ └────────────────┘
          │
          ▼
┌──────────────────────────────────────────────────────┐
│              OBSERVABILITY STACK                       │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────┐   │
│  │ Prometheus  │ │   Grafana   │ │   GlitchTip     │   │
│  │  (Metrics)  │ │(Dashboards) │ │ (Error Tracking)│   │
│  └─────────────┘ └─────────────┘ └─────────────────┘   │
└──────────────────────────────────────────────────────┘
```

### 2.2 Component Responsibilities

| Component | Technology | Responsibility | Scaling |
|-----------|------------|---------------|---------|
| **Frontend** | Next.js 16 + React 19 | Web UI, SSR, static generation | Vercel Edge (auto) |
| **Backend API** | FastAPI + Uvicorn | HTTP API, business logic | Render (manual/auto) |
| **PostgreSQL** | PostgreSQL 15 | Primary data persistence | Render managed (vertical) |
| **Redis** | Redis 7 | Cache, sessions, rate limiting | Render managed (vertical) |
| **Neo4j** | Neo4j 5 | Graph attribution, relationships | Aura/self-hosted |
| **ChromaDB** | ChromaDB 0.5 | Vector search, embeddings | In-memory + persistence |
| **Clerk** | SaaS | Authentication, user management | Clerk managed |
| **Cloudflare** | CDN + WAF | Edge caching, DDoS protection | Cloudflare managed |

---

## 3. Third-Party Services & SLAs

### 3.1 External Service Inventory

| Service | Provider | Purpose | SLA Target | Cost Model | Criticality |
|---------|----------|---------|------------|------------|-------------|
| **Clerk** | Clerk.dev | Authentication | 99.9% | Usage-based | **Critical** |
| **Gemini API** | Google | LLM generation | 99.5% | Pay-per-use | High |
| **TimeGPT** | Nixtla | Forecasting | 99.5% | API credits | Medium |
| **OpenAI** | OpenAI | Fallback LLM | 99.9% | Pay-per-use | Low |
| **Resend** | Resend | Email delivery | 99.9% | Usage-based | Medium |
| **WhatsApp API** | Meta | Messaging | 99.5% | Pay-per-use | Medium |
| **Langfuse** | Langfuse | LLM observability | 99.5% | Usage-based | Low |
| **Sentry/GlitchTip** | Self-hosted | Error tracking | Self-managed | Free tier | High |
| **Render** | Render | Backend hosting | 99.9% | Free tier | **Critical** |
| **Vercel** | Vercel | Frontend hosting | 99.99% | Free tier | **Critical** |
| **Cloudflare** | Cloudflare | CDN + WAF | 99.99% | Free tier | **Critical** |
| **PostgreSQL** | Render | Database | 99.9% | Free tier | **Critical** |
| **Redis** | Render | Cache | 99.9% | Free tier | **Critical** |
| **Neo4j** | Self/Aura | Graph DB | TBD | TBD | Medium |

### 3.2 Service Dependency Map

```
Frontend (Vercel)
    ├── Clerk (Auth) ──────── REQUIRED ──── Fail: No login
    ├── Backend API (Render) ─ REQUIRED ─── Fail: No data
    │       ├── PostgreSQL ───── REQUIRED ─── Fail: Degraded
    │       ├── Redis ────────── REQUIRED ─── Fail: Degraded (SQLite fallback)
    │       ├── Neo4j ────────── OPTIONAL ─── Fail: Simulation mode
    │       ├── ChromaDB ─────── OPTIONAL ─── Fail: Search disabled
    │       ├── TimeGPT ──────── OPTIONAL ─── Fail: Statistical fallback
    │       ├── Gemini ───────── OPTIONAL ─── Fail: Demo mode
    │       └── Resend ───────── OPTIONAL ─── Fail: Email queued
    └── Cloudflare (CDN) ──── OPTIONAL ─── Fail: Slower loads
```

### 3.3 SLA Compliance Monitoring

| Service | Uptime Check | Alert Threshold | Escalation |
|---------|--------------|-----------------|------------|
| Clerk | `/api/v1/health/ready` | < 99.9% (monthly) | P1 incident |
| Backend API | UptimeRobot/Statuspage | < 99.9% (monthly) | P0 incident |
| PostgreSQL | Render dashboard | < 99.9% (monthly) | P0 incident |
| Redis | `/health/ready` | < 99.9% (monthly) | P1 incident |
| External APIs | `/health/ready` (degraded) | N/A | Log only |

---

## 4. Versioning & Compatibility Matrix

### 4.1 Runtime Versions

| Component | Current Version | Minimum Supported | Latest Tested | Upgrade Policy |
|-----------|----------------|------------------|---------------|----------------|
| **Python** | 3.12.10 | 3.12.x | 3.12.10 | Quarterly review |
| **Node.js** | 20.x | 20.x | 20.x (LTS) | Track LTS |
| **PostgreSQL** | 15.x | 15.x | 15.x | Annual review |
| **Redis** | 7.x | 7.x | 7.x | Track stable |
| **Neo4j** | 5.x | 5.x | 5.15 | Track releases |
| **FastAPI** | 0.135.1 | 0.110+ | 0.135.1 | Track minor |
| **Next.js** | 16.1.6 | 16.x | 16.1.6 | Track minor |
| **React** | 19.2.3 | 19.x | 19.2.3 | Track minor |

### 4.2 API Version Compatibility

| API Version | Status | Supported Until | Breaking Changes |
|-------------|--------|-----------------|------------------|
| **v1** (current) | Active | TBD 2027 | None planned |
| **v2** | Planned | N/A | N/A |

### 4.3 Dependency Update Policy

| Category | Update Frequency | Testing Required | Approval |
|------------|-----------------|------------------|----------|
| **Security patches** | Immediate | Smoke tests | Automated |
| **Minor versions** | Monthly | Full test suite | PR review |
| **Major versions** | Quarterly | Full regression | Architecture review |
| **Deprecated deps** | Replace within 6 months | Migration tests | Tech lead |

---

## 5. Scaling Strategy

### 5.1 Horizontal Scaling (Kubernetes)

| Component | Min Replicas | Max Replicas | HPA Metric | Target |
|-----------|-------------|-------------|-----------|--------|
| **Backend API** | 2 | 10 | CPU > 70% | Auto-scale |
| **Frontend** | N/A | N/A | Vercel Edge | Auto-scale |
| **PostgreSQL** | 1 | 1 | Vertical only | Manual upgrade |
| **Redis** | 1 | 1 | Vertical only | Manual upgrade |

### 5.2 Vertical Scaling

| Component | Current | Target Growth | Max Limit |
|-----------|---------|---------------|-----------|
| **Backend CPU** | 250m (0.25 cores) | 500m | 2000m |
| **Backend Memory** | 512Mi | 1Gi | 2Gi |
| **PostgreSQL** | Render free tier | Pro tier | Pro tier |
| **Redis** | Render free tier | Pro tier | Pro tier |

### 5.3 Caching Strategy (4-Tier)

| Tier | Technology | Scope | TTL | Hit Rate Target |
|------|-----------|-------|-----|----------------|
| **L1** | In-memory (Python dict) | Request-scoped | None | N/A |
| **L2** | Redis | Cross-request | 1-60 min | > 80% |
| **L3** | SQLite (async) | Persistent | 1-24 hr | > 60% |
| **L4** | Cloudflare Edge | Global | 1-7 days | > 40% |

### 5.4 Database Scaling

| Strategy | Implementation | Status |
|----------|---------------|--------|
| **Read replicas** | Not implemented | ⚠️ Future |
| **Connection pooling** | asyncpg + psycopg-pool | ✅ |
| **Query optimization** | Index review needed | ⚠️ |
| **Sharding** | Not required (scale vertical) | N/A |

---

## 6. Kubernetes Deployment Architecture

### 6.1 K8s Manifests Inventory

| Manifest | Purpose | Namespace | Status |
|----------|---------|-----------|--------|
| `k8s/deployment.yaml` | Backend API deployment | default | ✅ |
| `k8s/hpa.yaml` | Horizontal Pod Autoscaler | default | ✅ |
| `k8s/configmap.yaml` | Non-secret config | default | ✅ |
| `k8s/service.yaml` | Service definition | default | ✅ |
| `k8s/ingress.yaml` | Ingress rules | default | ⚠️ Verify |
| `k8s/secret.yaml` | Secrets (template) | default | 🔒 Manual |

### 6.2 Deployment Configuration

```yaml
# k8s/deployment.yaml (excerpt)
spec:
  replicas: 2  # Initial, HPA manages scaling
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        readOnlyRootFilesystem: true
      containers:
        - name: api
          resources:
            requests:
              memory: "256Mi"
              cpu: "100m"
            limits:
              memory: "512Mi"
              cpu: "250m"
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 15
```

### 6.3 HPA Configuration

```yaml
# k8s/hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: bharatmarket-ai-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: bharatmarket-ai-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```

---

## 7. Disaster Recovery

### 7.1 Recovery Objectives

| Component | RPO (Data Loss) | RTO (Downtime) | Strategy |
|-----------|----------------|----------------|----------|
| **PostgreSQL** | 24 hours | 1 hour | Daily snapshots |
| **Redis** | 0 (ephemeral) | 5 minutes | AOF + RDB |
| **Neo4j** | 24 hours | 2 hours | Daily export |
| **ChromaDB** | 1 week | 4 hours | Weekly snapshot |
| **Application** | N/A | 10 minutes | Container rebuild |

### 7.2 Backup Procedures

| Data Store | Backup Method | Frequency | Retention | Verification |
|------------|--------------|-----------|-----------|--------------|
| **PostgreSQL** | Render snapshots | Daily | 7 days | Monthly restore test |
| **Redis** | AOF + RDB | Continuous | 1 day | Weekly restore test |
| **Neo4j** | `neo4j-admin dump` | Daily | 7 days | Monthly restore test |
| **ChromaDB** | File copy | Weekly | 4 weeks | Monthly restore test |
| **Code/Config** | Git + Docker images | Every commit | Infinite | CI build verification |

### 7.3 Failover Procedures

```
SCENARIO 1: PostgreSQL Primary Failure
1. Detect: Health check fails, alerts fire
2. Assess: Confirm failure via multiple probes
3. Switch: Render auto-failover to standby (if Pro tier)
4. Verify: Application connects to new primary
5. Recover: Investigate root cause, restore if needed

SCENARIO 2: Backend API Failure
1. Detect: K8s health checks fail
2. Assess: Check logs for error patterns
3. Restart: K8s auto-restarts failed pods
4. Scale: HPA may spin up additional pods
5. Verify: Traffic routes to healthy pods
6. Root Cause: Analyze logs, patch if needed

SCENARIO 3: Region Failure (Multi-region not yet implemented)
1. Detect: Region-wide health check failures
2. Decision: Activate DR region (manual)
3. Switch DNS: Route53 failover to DR
4. Verify: DR environment serving traffic
5. Recovery: Restore primary region
```

### 7.4 Business Continuity

| Function | Manual Fallback | Recovery Time |
|----------|----------------|---------------|
| **Campaign Generation** | Manual template use | 24 hours |
| **Analytics** | Spreadsheet exports | 48 hours |
| **User Management** | Clerk dashboard | Immediate |
| **Payments** | N/A (not implemented) | N/A |

---

## 8. Dependency Failure Modes

### 8.1 Failure Impact Matrix

| Dependency | Failure Mode | Impact | Mitigation | Detection |
|------------|--------------|--------|------------|-----------|
| **Clerk** | Auth service down | Cannot login | 24h JWT cache | Health check |
| **PostgreSQL** | DB unavailable | Service down | Read-only mode | Health check |
| **Redis** | Cache unavailable | Slower responses | SQLite fallback | Health check |
| **Neo4j** | Graph DB down | No attribution | Simulation mode | Lazy init |
| **ChromaDB** | Vector DB down | No search | Skip feature | Lazy init |
| **TimeGPT** | API error | Reduced accuracy | Statistical fallback | Try/catch |
| **Gemini** | API error | Demo mode | Mock responses | Try/catch |
| **Cloudflare** | CDN error | Slower loads | Direct origin | Status page |

### 8.2 Circuit Breaker Status

| Service | Circuit Breaker | Timeout | Fallback | Status |
|---------|-----------------|---------|----------|--------|
| **TimeGPT** | ✅ Tenacity | 30s | XGBoost local | ✅ |
| **Gemini** | ✅ Tenacity | 60s | Mock response | ✅ |
| **Clerk JWKS** | ✅ Cache | 10s | 24h cache | ✅ |
| **PostgreSQL** | ❌ None | N/A | Read-only | ⚠️ |
| **Redis** | ❌ None | N/A | SQLite | ⚠️ |

### 8.3 Graceful Degradation Implementation

```python
# Current implementation (backend/api/main.py:428-474)
async def readiness_probe(fail_on_degraded: bool = True):
    # Critical: Postgres + Redis
    # Optional: Neo4j (simulation mode)
    # Status: healthy | degraded | unhealthy
    
    if not critical_healthy:
        return 503  # Kubernetes removes from LB
    elif all_healthy:
        return 200  # healthy
    else:
        return 200  # degraded (with simulation flags)
```

---

## 9. Infrastructure as Code

### 9.1 Docker Configuration

**Multi-stage Dockerfile** (`Dockerfile`):
- Builder stage: Compile dependencies
- Production stage: ~180MB image (vs 1.66GB)
- Non-root user (`appuser`)
- Health check configured
- Gunicorn + Uvicorn workers

**Docker Compose** (`docker-compose.yml`):
- Full stack: PostgreSQL, Redis, Neo4j, Backend
- Health checks on all services
- Volume persistence
- Optional: Grafana, Prometheus, Streamlit

### 9.2 Configuration Management

| Environment | Config Source | Secrets Management |
|-------------|--------------|-------------------|
| **Local** | `.env` file | Local only |
| **CI** | GitHub Secrets | GitHub encrypted |
| **Staging** | Render env vars | Render encrypted |
| **Production** | Render env vars | Render encrypted |

### 9.3 Infrastructure Drift Detection

```bash
# CI check (from ci-cd.yml:72-76)
docker-compose -f docker-compose.yml config -q
docker-compose -f docker-compose.override.yml config -q || echo "Override valid"
docker-compose -f docker-compose.integration.yml config -q
```

---

## 10. Evidence Collection

### 10.1 Architecture Artifacts

| Artifact | Location | Update Frequency |
|----------|----------|-----------------|
| **C4 Diagrams** | `docs/ARCHITECTURE.md` | On major changes |
| **Dependency Graph** | `requirements.txt`, `package.json` | On every PR |
| **Network Diagram** | This document | Quarterly |
| **Data Flow Diagram** | `docs/ARCHITECTURE.md` | On major changes |
| **Threat Model** | `docs/production-readiness/security.md` | Quarterly |

### 10.2 Capacity Planning Evidence

| Metric | Source | Retention |
|--------|--------|-----------|
| **CPU/Memory usage** | Render dashboard / Prometheus | 30 days |
| **Request rates** | Prometheus / Cloudflare | 90 days |
| **Database size** | PostgreSQL metrics | 1 year |
| **Cache hit rates** | Redis INFO | 30 days |
| **Error rates** | GlitchTip / Prometheus | 90 days |

---

## 11. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| **Architecture Clarity** | 20% | 70 | 90% | 🟡 |
| **Dependency Mgmt** | 20% | 60 | 85% | 🟡 |
| **Scalability** | 20% | 65 | 85% | 🟡 |
| **Disaster Recovery** | 20% | 40 | 80% | 🔴 |
| **Documentation** | 20% | 60 | 85% | 🟡 |
| **TOTAL** | 100% | **59** | **85%** | **🔴** |

---

## 12. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| ARC-001 | Implement PostgreSQL read replicas | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| ARC-002 | Create multi-region DR plan | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| ARC-003 | Implement automated backup verification | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| ARC-004 | Document all third-party SLAs | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| ARC-005 | Create capacity planning runbook | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| ARC-006 | Implement circuit breakers for DB | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| ARC-007 | Test disaster recovery procedures | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| ARC-008 | Document upgrade procedures | <OWNER> | P3 | <DATE> | 🔴 Not Started |

---

## 13. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Solutions Architect | | | |
| SRE Lead | | | |
| Product Owner | | | |
| Security Architect | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 1 month>
