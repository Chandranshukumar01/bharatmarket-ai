# Phase 3: Read Replica Architecture (10k RPS)

Implement PostgreSQL read replica setup with 1 primary + 3 replicas, SQLAlchemy read/write routing, and PgBouncer connection pooling to achieve 10k RPS.

## Architecture Overview

```
                      ┌─────────────────┐
                      │  Load Balancer  │
                      └────────┬────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
       ┌──────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐
       │  FastAPI    │  │  FastAPI    │  │  FastAPI    │
       │  Instance 1 │  │  Instance 2 │  │  Instance N │
       └──────┬──────┘  └──────┬──────┘  └──────┬──────┘
              │                │                │
              └────────────────┼────────────────┘
                               │
              ┌────────────────┼────────────────┐
              │   READS        │   WRITES       │
              │                │                │
       ┌──────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐
       │ PgBouncer   │  │ PgBouncer   │  │ PgBouncer   │
       │ (Replicas)  │  │ (Replicas)  │  │ (Primary)   │
       └──────┬──────┘  └──────┬──────┘  └──────┬──────┘
              │                │                │
       ┌──────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐
       │  Replica 1  │  │  Replica 2  │  │   Primary   │
       │  (Read)     │  │  (Read)     │  │   (Write)   │
       └─────────────┘  └─────────────┘  └─────────────┘
              │                │                │
              └────────────────┴────────────────┘
                               │
                      ┌────────▼────────┐
                      │  Streaming      │
                      │  Replication  │
                      └─────────────────┘
```

## Components

### 1. Database Routing Manager (`backend/services/db_routing.py`)
- Manages primary (write) and replica (read) connections
- Round-robin load balancing across replicas
- Connection pooling optimized for each type

### 2. Session Routing (`backend/db/session_routing.py`)
- `get_read_session()` - Routes SELECT queries to replicas
- `get_write_session()` - Routes INSERT/UPDATE/DELETE to primary
- `get_session(read_only=True/False)` - Generic session with routing

### 3. PostgreSQL Replication (`config/postgres/replication.yml`)
- Primary server configuration with WAL archiving
- 3 read replicas with hot standby
- Streaming replication for real-time sync

## Environment Variables

```bash
# Primary database (writes)
DATABASE_URL=postgresql+asyncpg://bharatmarket:password@localhost:5432/bharatmarket

# Replica databases (reads) - comma-separated
DATABASE_REPLICA_URLS=postgresql+asyncpg://bharatmarket:password@localhost:5433/bharatmarket,postgresql+asyncpg://bharatmarket:password@localhost:5434/bharatmarket,postgresql+asyncpg://bharatmarket:password@localhost:5435/bharatmarket

# PgBouncer (recommended for production)
DATABASE_URL=postgresql+asyncpg://bharatmarket:password@localhost:6432/bharatmarket  # Primary via PgBouncer
DATABASE_REPLICA_URLS=postgresql+asyncpg://bharatmarket:password@localhost:6433/bharatmarket  # Replicas via PgBouncer
```

## Usage Examples

### Read Operations (Uses Replicas)

```python
from backend.db.session_routing import get_read_session
from sqlalchemy import select

async def get_user(user_id: int):
    async with get_read_session() as session:
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one()
```

### Write Operations (Uses Primary)

```python
from backend.db.session_routing import get_write_session

async def create_user(name: str, email: str):
    async with get_write_session() as session:
        user = User(name=name, email=email)
        session.add(user)
        await session.commit()
        return user
```

### Generic with Explicit Routing

```python
from backend.db.session_routing import get_session

async def get_or_create_user(user_id: int):
    # Try to read from replica
    async with get_session(read_only=True) as session:
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if user:
            return user
    
    # Not found, create on primary
    async with get_session(read_only=False) as session:
        user = User(id=user_id, name="New User")
        session.add(user)
        await session.commit()
        return user
```

## Connection Pool Sizing (10k RPS)

| Component | Pool Size | Max Overflow | Total | Notes |
|-----------|-----------|--------------|-------|-------|
| **Primary** | 15 | 5 | 20 | Handles all writes + some reads |
| **Each Replica** | 10 | 10 | 20 | 3 replicas = 60 total read connections |
| **PgBouncer Primary** | 50 | - | 50 | Multiplexes app connections |
| **PgBouncer Replicas** | 50 | - | 50 | Multiplexes across 3 replicas |

**Total Capacity:**
- Read capacity: 3 replicas × 20 connections = 60 concurrent reads
- Write capacity: 1 primary × 20 connections = 20 concurrent writes
- With PgBouncer: 1000+ app connections multiplexed to 70 DB connections

## Query Routing Rules

| Operation | Route To | Example |
|-----------|----------|---------|
| `SELECT` (no transaction) | Replica | `SELECT * FROM users` |
| `SELECT` (in transaction) | Primary | `BEGIN; SELECT...; UPDATE...; COMMIT` |
| `INSERT` | Primary | `INSERT INTO users...` |
| `UPDATE` | Primary | `UPDATE users SET...` |
| `DELETE` | Primary | `DELETE FROM users...` |
| `UPSERT` | Primary | `INSERT... ON CONFLICT UPDATE` |
| `CALL/EXECUTE` | Primary | Stored procedures |

## Monitoring

### Key Metrics

```python
# Database connection metrics
db_primary_connections_active = Gauge
db_replica_connections_active = Gauge
db_replica_index = Counter  # Round-robin tracking

# Query routing metrics
db_queries_total = Counter['operation', 'destination']  # read/write, primary/replica
db_query_duration = Histogram['operation', 'destination']

# Replication lag
postgres_replication_lag_seconds = Gauge['replica']
```

### Health Checks

```python
# Primary health
async def check_primary():
    try:
        engine = get_primary_engine()
        async with engine.connect() as conn:
            await conn.execute("SELECT 1")
        return True
    except Exception:
        return False

# Replica health
async def check_replicas():
    healthy = []
    for i, engine in enumerate(replica_engines):
        try:
            async with engine.connect() as conn:
                result = await conn.execute("SELECT pg_is_in_recovery()")
                is_replica = result.scalar()
                if is_replica:
                    healthy.append(i)
        except Exception:
            pass
    return healthy
```

## Docker Compose Setup

```yaml
# Primary database
postgres-primary:
  image: postgres:16-alpine
  environment:
    POSTGRES_USER: bharatmarket
    POSTGRES_PASSWORD: ${DB_PASSWORD}
    POSTGRES_DB: bharatmarket
    PGDATA: /var/lib/postgresql/data/pgdata
  volumes:
    - postgres_primary_data:/var/lib/postgresql/data
  ports:
    - "5432:5432"
  command: >
    postgres -c wal_level=replica -c max_wal_senders=10

# Replicas (3x)
postgres-replica-{1,2,3}:
  image: postgres:16-alpine
  environment:
    REPLICATE_FROM: postgres-primary
    POSTGRES_USER: bharatmarket
    POSTGRES_PASSWORD: ${DB_PASSWORD}
  ports:
    - "543{3,4,5}:5432"
  command: >
    bash -c "
      pg_basebackup -h postgres-primary -D /var/lib/postgresql/data -U replicator -P -v -R &&
      postgres -c hot_standby=on
    "

# PgBouncer
pgbouncer-primary:
  image: pgbouncer/pgbouncer:latest
  environment:
    DATABASES_HOST: postgres-primary
    POOL_MODE: transaction
    MAX_CLIENT_CONN: 1000
    DEFAULT_POOL_SIZE: 50
  ports:
    - "6432:5432"
```

## Expected Results (10k RPS)

| Metric | Before (5k RPS) | After (10k RPS) | Improvement |
|--------|-----------------|-----------------|-------------|
| **Max RPS** | 5k | 10k+ | **2× capacity** |
| **Read Capacity** | 1× | 3× | **3× read scaling** |
| **P99 Read Latency** | 50ms | 30ms | **40% faster** |
| **Primary DB Load** | 70% | 30% | **57% reduction** |
| **Fault Tolerance** | None | Per-replica | **Failure isolation** |

## Migration Guide

### Step 1: Deploy Read Replicas
```bash
docker-compose -f docker-compose.replicas.yml up -d postgres-primary postgres-replica-1 postgres-replica-2 postgres-replica-3
```

### Step 2: Update Environment
```bash
# .env
DATABASE_URL=postgresql+asyncpg://bharatmarket:password@localhost:5432/bharatmarket
DATABASE_REPLICA_URLS=postgresql+asyncpg://bharatmarket:password@localhost:5433/bharatmarket,postgresql+asyncpg://bharatmarket:password@localhost:5434/bharatmarket,postgresql+asyncpg://bharatmarket:password@localhost:5435/bharatmarket
```

### Step 3: Update Code to Use Routing
Replace existing session usage:
```python
# Before
from backend.db.session_v2 import AsyncSessionLocal
async with AsyncSessionLocal() as session:
    ...

# After (for reads)
from backend.db.session_routing import get_read_session
async with get_read_session() as session:
    ...

# After (for writes)
from backend.db.session_routing import get_write_session
async with get_write_session() as session:
    ...
```

### Step 4: Monitor Replication Lag
```sql
-- On primary
SELECT * FROM pg_stat_replication;

-- On replica
SELECT * FROM pg_stat_wal_receiver;
SELECT pg_last_xact_replay_timestamp();
```

## Troubleshooting

### Replica Lag Too High
```sql
-- Check lag on primary
SELECT client_addr, state, 
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), sent_lsn)) as lag
FROM pg_stat_replication;
```

### Connection Pool Exhausted
- Increase `pool_size` or `max_overflow`
- Check for connection leaks (ensure `session.close()`)
- Monitor `pool_timeout` errors

### Replica Out of Sync
```bash
# Re-initialize replica
docker-compose stop postgres-replica-1
rm -rf postgres_replica1_data
docker-compose up -d postgres-replica-1
```

## Summary

This Phase 3 implementation provides:

1. **Horizontal Read Scaling** - 3 replicas distribute read load
2. **Write Isolation** - Primary handles only writes
3. **Connection Multiplexing** - PgBouncer manages pools
4. **Fault Tolerance** - Replicas can be restarted independently
5. **10k RPS Capacity** - 2× increase over Phase 2

**Next: Phase 4 (Microservices for 20k+ RPS)**
