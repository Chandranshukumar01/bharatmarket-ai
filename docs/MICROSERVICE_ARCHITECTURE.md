# BharatMarket AI - Microservice Architecture Plan

## Current State: Modular Monolith
The system is currently a well-structured **modular monolith** with clear separation of concerns:

```
backend/
├── api/           # HTTP Layer
├── services/      # Business Logic
├── models/        # AI/ML Models
└── agents/        # LangGraph Agents
```

## Proposed Microservice Architecture

### Phase 1: Service Extraction (Recommended)

```mermaid
graph TB
    subgraph "API Gateway"
        GW[Kong/Traefik]
    end
    
    subgraph "Core Services"
        AUTH[Auth Service<br>Clerk Integration]
        PRED[Prediction Service<br>ML Models]
        CAMP[Campaign Service<br>Content Generation]
        ANAL[Analytics Service<br>Metrics & Trends]
    end
    
    subgraph "Data Layer"
        PG[(PostgreSQL)]
        REDIS[(Redis Cache)]
        NEO4J[(Neo4j Graph)]
    end
    
    GW --> AUTH
    GW --> PRED
    GW --> CAMP
    GW --> ANAL
    
    PRED --> REDIS
    PRED --> NEO4J
    CAMP --> PG
    ANAL --> REDIS
```

### Service Boundaries

| Service | Responsibility | Database | Communication |
|---------|---------------|----------|---------------|
| **Prediction Service** | ML inference, forecasting | Redis (cache), Neo4j (graph) | Sync REST |
| **Campaign Service** | Content generation, validation | PostgreSQL | Async (RabbitMQ) |
| **Analytics Service** | Metrics, dashboards, reporting | Redis, TimescaleDB | Sync REST |
| **Auth Service** | Authentication, authorization | Clerk (external) | Sync REST |

### Phase 2: Event-Driven Architecture

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant Campaign
    participant MessageQueue
    participant Prediction
    participant Analytics
    
    Client->>Gateway: POST /campaigns/generate
    Gateway->>Campaign: Forward request
    Campaign->>MessageQueue: CampaignCreated event
    Campaign-->>Gateway: 202 Accepted
    
    MessageQueue->>Prediction: Process prediction
    MessageQueue->>Analytics: Record metrics
    
    Prediction-->>MessageQueue: PredictionComplete event
    Analytics-->>MessageQueue: MetricsRecorded event
```

## Implementation Recommendations

### When to Migrate
- ✅ **Now**: Continue with modular monolith (sufficient for 10K+ daily users)
- 🔄 **Scale trigger**: When single-service latency exceeds 500ms P95
- 🔄 **Team trigger**: When team size exceeds 5 developers

### Technology Choices
- **Container Orchestration**: Kubernetes (GKE/EKS) or Railway
- **Service Mesh**: Istio (optional, for observability)
- **Message Queue**: RabbitMQ or Redis Streams
- **API Gateway**: Kong or AWS API Gateway

### Cost Estimate (Monthly)
| Component | Free Tier | Production |
|-----------|-----------|------------|
| Kubernetes (3 nodes) | - | $150 |
| Database (managed) | $0 | $50 |
| Redis (managed) | $0 | $15 |
| Message Queue | $0 | $25 |
| **Total** | $0 | ~$240 |

## Conclusion
The current modular monolith is **production-ready** and can scale to thousands of users. Microservice migration should be triggered by specific scaling needs, not preemptively.
