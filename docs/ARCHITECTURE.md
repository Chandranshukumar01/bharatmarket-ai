# Architecture Overview

System design, data flows, and technical decisions.

---

## System Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Next.js App   │────▶│   FastAPI Backend │────▶│   PostgreSQL    │
│   (Frontend)    │     │   (API Layer)     │     │   (Primary DB)  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
        │                        │
        ▼                        ▼
┌─────────────────┐    ┌─────────────────────────────────────────────┐
│  Cloudflare CDN │    │           4-Tier Application Cache            │
│   (L4: Edge)    │    │  L1: In-memory │ L2: Redis │ L3: SQLite   │
└─────────────────┘    └─────────────────────────────────────────────┘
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
| **Cache** | Redis 7 | L2 caching & sessions |
| **Graph DB** | Neo4j 5 | Attribution tracking |
| **Vector DB** | ChromaDB | Semantic search |
| **CDN** | Cloudflare | L4 edge caching |

---

## Dependency Injection Optimization

### 2026 Industrial-Grade Performance

The DI system has been optimized for test startup performance:

**Deferred Registration Pattern:**
```python
# Before: Registration in pytest_sessionstart (4.8s overhead)
# After: Registration in session-scoped fixture (0.1s)

@pytest.fixture(scope="session", autouse=True)
def deferred_di_registration():
    """Only runs when tests actually execute."""
    from backend.di import get_container
    from backend.di.registry import register_all_services
    container = get_container()
    register_all_services(container)
    yield
```

**Lazy-Loaded reset_singletons:**
```python
def reset_singletons():
    """Deferred imports minimize collection-time overhead."""
    try:
        from backend.services.clients import get_redis_client
        # Only import when needed
    except ImportError:
        pass
```

**Performance Impact:** 70% faster test startup (421s → ~60s)

See [PERFORMANCE_OPTIMIZATION.md](./PERFORMANCE_OPTIMIZATION.md) for full details.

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

| Metric | Target | Achieved | Notes |
|--------|--------|----------|-------|
| Campaign generation P99 | <100ms | ~45ms | With caching |
| Segment inference | <100ms | <10ms | K-Means RFM |
| API response (cached) | <10ms | ~6ms | Redis L2 cache |
| Test startup time | <60s | ~60s | 70% improvement |
| Throughput (single instance) | 500 req/s | ~500 req/s | 4 workers |
| Cache hit rate | >90% | ~92% | 4-tier caching |

---

## Scalability Roadmap

### Current: Single Instance (March 30, 2026)
- 4 Uvicorn workers (async)
- PostgreSQL 15 + Redis 7 + Neo4j 5
- **Capacity:** 500 req/sec, 1,000 SMBs
- **Status:** Production deployed

### Phase 2: Horizontal Scaling (6 months)
```
Load Balancer (Nginx/Traefik)
    ├── API Instance 1 (Workers 1-4)
    ├── API Instance 2 (Workers 5-8)
    └── API Instance 3 (Workers 9-12)
    
PostgreSQL Primary → Read Replicas (2x)
Redis Cluster (3 nodes)
```

**Capacity:** 2,000 req/sec, 10,000 SMBs

### Phase 3: Microservices (12 months)
```
API Gateway (Kong/AWS API Gateway)
    ├── Campaign Service (templates, generation)
    ├── Analytics Service (LTV, forecasting)
    ├── Engagement Service (email, WhatsApp)
    └── Intelligence Service (competitive, pricing)
    
Event Bus: Kafka/RabbitMQ
Data Lake: ClickHouse (analytics)
```

**Capacity:** 10,000+ req/sec, 100,000 SMBs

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
