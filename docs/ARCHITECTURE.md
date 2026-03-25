# Architecture Overview

System design, data flows, and technical decisions.

---

## System Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Next.js App   │────▶│   FastAPI Backend │────▶│   PostgreSQL    │
│   (Frontend)    │     │   (API Layer)     │     │   (Primary DB)  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
┌───────────────┐    ┌─────────────────┐    ┌─────────────────┐
│    Redis      │    │    Neo4j        │    │   ChromaDB      │
│   (Cache)     │    │  (Attribution)  │    │  (Vector Store) │
└───────────────┘    └─────────────────┘    └─────────────────┘
```

---

## Technology Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Frontend** | Next.js 16, React 19, Tailwind CSS | Web UI |
| **Backend** | FastAPI, Pydantic, Uvicorn | API Server |
| **AI/ML** | LangGraph, TimeGPT, XGBoost | Workflow & Prediction |
| **Database** | PostgreSQL 15 | Primary datastore |
| **Cache** | Redis 7 | Caching & sessions |
| **Graph DB** | Neo4j 5 | Attribution tracking |
| **Vector DB** | ChromaDB | Semantic search |

---

## Data Flow: Campaign Generation

```
Client Request
    │
    ▼
FastAPI Middleware
    ├── Security Headers
    ├── Rate Limiting (Redis)
    └── Authentication (Clerk/API Key)
    │
    ▼
Campaign Router
    ├── Input Validation
    └── Cache Check (Redis)
    │
    ▼
LangGraph Workflow
    ├── Cultural Context Retrieval
    ├── Template Generation
    └── Content Personalization
    │
    ▼
Response
    ├── Campaign Content (Multi-language)
    ├── Cultural Validation Score
    └── Expected ROI
```

---

## Database Schema

### Core Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `businesses` | SMB profiles | id, city, business_type |
| `customers` | Customer data | id, business_id, segment_id |
| `campaign_runs` | Generated campaigns | id, city, festival, content |
| `customer_segments` | RFM segments | id, business_id, segment_type |
| `prediction_runs` | ML predictions | city, festival, predicted_value |

### Indexes

```sql
-- Fast campaign lookups
CREATE INDEX idx_campaigns_city_festival 
ON campaign_runs(city, festival, business_type);

-- Segment queries
CREATE INDEX idx_customers_segment 
ON customers(business_id, segment_id);
```

---

## Key Design Decisions

### 1. Async Architecture

**Decision:** Use FastAPI with async/await throughout.

**Rationale:**
- Handles 100+ concurrent requests per worker
- Non-blocking I/O for database and external APIs
- 3x throughput vs synchronous frameworks

### 2. Redis Caching Strategy

| Data Type | TTL | Rationale |
|-----------|-----|-----------|
| Campaign templates | 1 hour | Festival data changes slowly |
| Customer segments | 24 hours | Recalculated daily |
| Health checks | 10 seconds | Dynamic status |

### 3. K-Means Segmentation (ADR 001)

**Chosen:** K-Means with 7 features

**Features:**
- RFM (Recency, Frequency, Monetary)
- City tier
- Region
- Festival engagement

**Performance:** 10ms inference, 90% business comprehension

### 4. GraphRAG with Neo4j

**Use Case:** Campaign attribution tracking

**Benefits:**
- Multi-touch attribution
- Customer journey visualization
- Relationship-based insights

**Note:** Optional - system works without Neo4j

---

## Performance Targets

| Metric | Target | Achieved |
|--------|--------|----------|
| Campaign generation P99 | <100ms | 45ms |
| Segment inference | <100ms | 10ms |
| API response (cached) | <10ms | 6ms |
| Startup time | <5s | 3s |

---

## Scalability Roadmap

### Current: Single Instance
- 4 Uvicorn workers
- 1 PostgreSQL + Redis
- **Capacity:** 500 req/sec

### Phase 2: Horizontal Scaling
- Load balancer + 3 API instances
- Read replicas (2x)
- Redis Cluster
- **Capacity:** 2,000 req/sec

### Phase 3: Microservices
- Campaign Service
- Analytics Service
- Event Bus (Kafka)
- **Capacity:** 10,000+ req/sec

---

## Security Architecture

### Layers

1. **Network:** HTTPS only, CORS restrictions
2. **Application:** Rate limiting, input validation
3. **Authentication:** Clerk JWT or API keys
4. **Data:** SQL injection protection (ORM)
5. **Infrastructure:** Secrets management, least privilege

---

## Monitoring

### Metrics

```python
# Application
REQUEST_LATENCY = Histogram('http_request_duration_seconds')
ACTIVE_CONNECTIONS = Gauge('db_connections_active')
CACHE_HIT_RATE = Gauge('redis_cache_hit_ratio')

# Business
CAMPAIGNS_GENERATED = Counter('campaigns_total')
PREDICTION_ACCURACY = Histogram('prediction_accuracy')
```

### Stack

- **Metrics:** Prometheus + Grafana
- **Logs:** Structured (structlog)
- **Errors:** GlitchTip (Sentry-compatible)
- **Health:** `/health/ready`, `/health/live`

---

## Further Reading

- [ADR 001: K-Means Segmentation](adr/001-k-means-segmentation.md)
- [ADR 002: Neo4j Attribution](adr/002-neo4j-attribution.md)
- [API Reference](API_REFERENCE.md)
- [Contributing Guide](CONTRIBUTING.md)
