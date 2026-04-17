# 03 - DATABASE SCHEMA & MODELS

**Purpose**: Complete database structure before reorganization  
**Snapshot Date**: April 3, 2026

---

## Database Architecture

### Primary Database: PostgreSQL
- **Connection**: Via `backend/db/connection.py`
- **Session Management**: `backend/db/session.py` → `get_session()`, `SessionLocal`
- **ORM**: SQLAlchemy with async support

### Cache/Queue: Redis
- **Connection**: `config/settings.py` → `redis_url`
- **Usage**: Caching, rate limiting, sessions

### Vector Store: ChromaDB
- **Usage**: RAG, semantic search
- **Connection**: `services/vector_store/`

### Graph DB: Neo4j
- **Usage**: Attribution, relationships
- **Connection**: `services/graph_attribution.py`

### SQLite (Local/Dev)
- **Files**: `data/bharatmarket.db`, `data/test.db`
- **Usage**: Local development, predictions cache

---

## SQLAlchemy Models Location

### Current Locations (WILL CONSOLIDATE):

| Model File | Location | Purpose | Target After Reorg |
|------------|----------|---------|-------------------|
| `base.py` | `backend/db/` | SQLAlchemy Base | `core/db/base.py` |
| `models.py` | `backend/db/` | Main models | `core/db/models.py` |
| `db_models.py` | `services/` | **DUPLICATE** | Merge into core |
| `vector_store.py` | `backend/db/` | Vector operations | `core/db/vector.py` |

### Domain Models (WILL MOVE):

| Domain | Model Location | Current Path | Target Path |
|--------|----------------|--------------|-------------|
| Campaign | `backend/models/campaign/` | 9 items | `domain/campaign/models/` |
| Segmentation | `backend/models/segmentation.py` | - | `domain/analytics/models.py` |
| Config | `backend/models/config_schemas.py` | - | `core/config/schemas.py` |
| LangGraph | `backend/models/langgraph_workflow.py` | - | `domain/ai/models.py` |

---

## Model Relationships (Documented)

### Campaign Domain Models
```
campaign/
├── campaign.py → Campaign model
├── campaign_performance.py → Performance metrics
├── campaign_audience.py → Audience targeting
├── campaign_budget.py → Budget tracking
├── campaign_content.py → Content variants
├── campaign_schedule.py → Scheduling
├── campaign_metrics.py → Analytics
├── campaign_festival.py → Festival associations
└── __init__.py
```

**Key Relationships**:
- Campaign → Performance (1:N)
- Campaign → Audience (1:N)
- Campaign → Budget (1:1)
- Campaign → Content (1:N)
- Campaign → Schedule (1:1)
- Campaign → Metrics (1:N)
- Campaign ↔ Festival (N:M)

### Analytics Models
```
segmentation.py
├── Segment model
├── SegmentRule model
└── SegmentAnalytics

analytics_store.py (service using models)
├── Event tracking
├── Conversion tracking
└── Funnel analysis
```

### User/Account Models
**Note**: User management likely in `db_models.py` or external (Clerk auth)

---

## Database Configuration

### PostgreSQL Config
```yaml
# config/postgres/ (1 item)
# config/settings.py

Settings:
  postgres_url: str
  postgres_pool_size: int = 20
  postgres_max_overflow: int = 10
```

### Connection Pooling
```python
# backend/db/session.py
async def get_session() -> AsyncSession:
    # Returns async SQLAlchemy session
    # Used by: api/dependencies.py, all services
```

### Migration Setup
```
alembic.ini → Migration configuration
migrations/ → Alembic migration scripts | 7 items
```

---

## Key Database Operations

### Current Service → DB Patterns

| Service | DB Operation | Model |
|---------|--------------|-------|
| `analytics_store.py` | CRUD | Event, Metric |
| `prediction_service.py` | Read/Write | Prediction |
| `consent_manager.py` | CRUD | Consent |
| `segmentation_service.py` | CRUD | Segment |
| `attribution_service.py` | Complex queries | Attribution |
| `search_service.py` | Full-text search | Search index |

---

## Vector Store Schema

### ChromaDB Collections
```
vector_store/
├── embeddings.py → Embedding generation
├── store.py → ChromaDB interface
└── [other files]

Collections:
├── campaigns → Campaign embeddings
├── documents → Document chunks
├── queries → Query embeddings
└── [others]
```

### Usage Pattern
```python
# services/search_service.py
# services/graphrag_vector.py
# services/rag_chroma.py

All use: backend/db/vector_store.py
```

---

## Graph Database Schema (Neo4j)

### Attribution Graph
```
graph_attribution.py

Nodes:
├── User
├── Campaign
├── Touchpoint
├── Conversion
└── Event

Edges:
├── USER → CAMPAIGN (viewed)
├── USER → TOUCHPOINT (interacted)
├── TOUCHPOINT → CONVERSION (led_to)
├── CAMPAIGN → CONVERSION (attributed_to)
└── EVENT → TOUCHPOINT (part_of)
```

### RAG Graph
```
graphrag.py

Nodes:
├── Document
├── Chunk
├── Entity
└── Relationship

Edges:
├── DOCUMENT → CHUNK (contains)
├── CHUNK → ENTITY (mentions)
├── ENTITY → ENTITY (related_to)
```

---

## Cache Schema (Redis)

### Key Patterns
```
prediction:{city}:{festival} → Prediction cache
campaign:{id}:metrics → Campaign metrics
user:{id}:segments → User segments
search:{hash} → Search results
rate_limit:{user_id} → Rate limiting
session:{token} → User sessions
```

### Cache Services
```
ai_cache.py → LLM response cache
prediction_cache.py → Prediction results
cache_manager.py → Generic cache operations
```

---

## Data Flow Diagrams

### Campaign Creation Flow
```
API Request
  ↓
routes/campaigns/*.py
  ↓
services/campaign_*.py
  ↓
backend/db/session.py
  ↓
PostgreSQL (campaign tables)
  ↓
Redis (cache invalidation)
  ↓
Neo4j (attribution graph update)
```

### Prediction Flow
```
API Request
  ↓
routes/predictions.py
  ↓
services/prediction_orchestrator.py
  ↓
Redis (check cache)
  ├─ Cache Hit → Return
  └─ Cache Miss
       ↓
  services/prediction_service.py
       ↓
  TimeGPT API / Indian calibration
       ↓
  PostgreSQL (store prediction)
       ↓
  Redis (cache result)
```

### Analytics Flow
```
Event
  ↓
services/analytics_store.py
  ↓
PostgreSQL (event table)
  ↓
ChromaDB (embeddings)
  ↓
Neo4j (attribution graph)
  ↓
Redis (real-time metrics cache)
```

---

## Database Migrations

### Current Migration State
```
migrations/
├── versions/ → Migration scripts | 7 items
├── env.py → Alembic environment
├── script.py.mako → Template
└── README → Documentation
```

### Migration Commands
```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Run migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

---

## Post-Reorganization Target

### New DB Structure
```
backend/
└── core/
    └── db/
        ├── __init__.py
        ├── base.py          # SQLAlchemy Base
        ├── connection.py    # Connection pooling
        ├── session.py       # Session management
        ├── models.py        # ALL models consolidated
        ├── vector.py        # Vector operations
        └── migrations/      # Moved from root
```

### Domain Models
```
backend/
└── domain/
    ├── campaign/
    │   └── models.py      # Campaign domain models
    ├── analytics/
    │   └── models.py      # Analytics models
    ├── privacy/
    │   └── models.py      # Consent, DPDP models
    └── prediction/
        └── models.py      # Prediction models
```

---

## Recovery Procedures

### If DB Connections Break
1. Check `config/settings.py` → `postgres_url`
2. Verify `backend/db/connection.py`
3. Test with: `python -c "from backend.db.session import get_session; print('OK')"`

### If Migrations Fail
1. Check `alembic.ini` paths
2. Verify `migrations/env.py` imports
3. Run: `alembic current` to see current version
4. Fix: `alembic stamp head` or manual SQL

### If Cache Fails
1. Check Redis connection: `config/settings.py`
2. Test cache manager: `services/cache_manager.py`
3. Clear cache: Redis FLUSHDB (careful!)

---

*Document your schema before touching it. Database changes are hard to undo.*
