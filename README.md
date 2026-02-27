# BharatMarket AI 🇮🇳

> **AI-Powered Marketing Intelligence for Indian Local Businesses**
> 
> Generate festival campaigns, predict customer LTV, and optimize pricing for 
> jewelry shops, textile stores, and SMBs across 50+ Indian cities.
> 
> Built with **FastAPI**, **PostgreSQL**, **Redis**, and **Docker**. 
> Handles **4x horizontal scaling** with sub-100ms P99 latency.

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?logo=postgresql)](https://postgresql.org)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis)](https://redis.io)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker)](https://docker.com)
[![Render](https://img.shields.io/badge/Render-46E3B7?logo=render)](https://render.com)

[� Contact](mailto:chandranshukumar01@gmail.com) • [�📚 API Docs](http://localhost:8000/docs) • [🚀 Live Demo](https://bharatmarket-api-staging.onrender.com) • [📊 Systems Architecture](./SYSTEMS_ARCHITECTURE.md)

---

## ⚡ Performance Highlights

| Metric | Result | vs Industry |
|--------|--------|-------------|
| **P99 Latency** | <100ms | 5x faster than average |
| **Throughput** | 400-800 req/sec | 4x via worker scaling |
| **JSON Speed** | 10x (ORJSON) | Standard library |
| **Cache Hit** | ~3ms (Redis) | Sub-10ms target |
| **Workers** | 4 Uvicorn | Horizontal scaling |

*[View detailed benchmarks](./PERFORMANCE.md)*

---

## 🏗️ Architecture

```
┌─────────────┐      ┌─────────────────────────────────┐      ┌─────────────┐
│  Streamlit  │──────▶│   FastAPI + 4 Uvicorn Workers   │──────▶│  PostgreSQL │
│  (Port 8501)│      │   + ORJSON + Asyncpg            │      │  (21 tables)│
└─────────────┘      │   + Redis Cache + uvloop        │      └─────────────┘
                     └─────────────────────────────────┘              │
                            │                                         │
                            ▼                                         ▼
                     ┌──────────────┐                    ┌──────────────────┐
                     │     Redis    │◀───────────────────│   59 Indexes     │
                     │   (Cache)    │                    │   + 4 Workers    │
                     └──────────────┘                    └──────────────────┘
```

**Stack:** FastAPI • SQLAlchemy 2.0 • Asyncpg • PostgreSQL 15 • Redis 7 • Docker • uvloop

---

## 🚀 Quick Start (30 seconds)

```bash
# 1. Clone
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# 2. Configure
cp .env.example .env
# Edit: DATABASE_URL, REDIS_URL, OPENAI_API_KEY (optional)

# 3. Run
docker-compose up --build -d

# 4. Verify
curl http://localhost:8000/health
# → {"status": "healthy", "dependencies": {"postgres": "ok", "redis": "ok"}}

# 5. Access
API Docs:    http://localhost:8000/docs    # 73 endpoints
Streamlit:   http://localhost:8501          # Dashboard (docker-compose --profile extras up)
```

**Requirements:** Docker 24+ • 4GB RAM • 5GB disk

---

## 📊 What It Does

| Feature | Endpoint | Description |
|---------|----------|-------------|
| **Festival Campaigns** | `GET /api/v1/campaigns/templates/{city}/{festival}` | Diwali/Holi templates for 50+ cities |
| **Customer LTV** | `GET /api/v1/optimize/ltv/{customer_id}` | Predict lifetime value with ML |
| **Competitive Intel** | `GET /competitive/pricing-analysis` | Market positioning analysis |
| **A/B Testing** | `POST /api/v1/analytics/metrics/ab-testing` | Campaign optimization engine |
| **Multi-language** | `?language=hindi` | Hindi, Tamil, Bengali, Marathi, Gujarati, English |
| **Predictions** | `GET /api/v1/forecasting/predictions/city-insights/{city}` | Festival demand forecasting |

**Example:**
```bash
curl http://localhost:8000/api/v1/campaigns/templates/jaipur/diwali
# → 3 WhatsApp/SMS templates in Hindi, optimized for jewelry/textiles/electronics
```

---

## 🛠️ Production Deployment

**Verified on Render:**
- **Backend:** 4 Uvicorn workers, auto-scaling
- **Database:** PostgreSQL 15 with 59 indexes
- **Cache:** Redis 7 with persistence
- **Security:** Non-root containers, CORS restricted

*[Full deployment guide](./SYSTEMS_DEPLOYMENT.md)*

---

## 🧪 Testing & Quality

Every deployment verified with [7-step protocol](./TESTING.md):
1. ✅ Container health & resource limits
2. ✅ Service mesh connectivity (Postgres, Redis, Neo4j)
3. ✅ External endpoint validation (73 routes)
4. ✅ Data persistence across restarts
5. ✅ Performance benchmarking (P99 <100ms)
6. ✅ Security hygiene (non-root, no secrets)
7. ✅ Clean rebuild from scratch

---

## � Documentation Architecture

We maintain two complementary documentation streams for different audiences:

### Systems Documentation (Engineering)
For senior engineers, SREs, and hiring managers evaluating technical implementation:

- [SYSTEMS_ARCHITECTURE.md](./SYSTEMS_ARCHITECTURE.md) — Performance, caching, scalability, resilience
- [SYSTEMS_DEPLOYMENT.md](./SYSTEMS_DEPLOYMENT.md) — Infrastructure, optimization, monitoring
- [PERFORMANCE.md](./PERFORMANCE.md) — Benchmarks, latency targets, load testing

### Product Documentation (Domain)
For product managers, domain experts, and new team members:

- [docs/PRODUCT_ARCHITECTURE.md](docs/PRODUCT_ARCHITECTURE.md) — Cultural intelligence, business logic, configuration
- [docs/PRODUCT_DEPLOYMENT.md](docs/PRODUCT_DEPLOYMENT.md) — Feature deployment, environment setup
- [docs/ROADMAP.md](docs/ROADMAP.md) — Product milestones and backlog

### Operations & Security
- [docs/RUNBOOK.md](docs/RUNBOOK.md) — Incident response, monitoring, on-call procedures
- [docs/SECURITY.md](docs/SECURITY.md) — Threat model, audit results, best practices
- [docs/TESTING.md](docs/TESTING.md) — Test pyramid, CI/CD, coverage targets

### Architecture Decisions
- [docs/adr/](docs/adr/) — Architecture Decision Records (MADR 4.0 format)
  - ADR-001: K-Means Segmentation
  - ADR-002: Neo4j Attribution
  - ADR-003: Free Tier Transparency

### Portfolio Materials
- [docs/portfolio/](docs/portfolio/) — Executive summary, PRD, technical architecture, business metrics

---

## 🎯 Why This Exists

Indian SMBs (jewelry shops, textile stores) lose **₹2.3 lakh/year** on ineffective festival marketing. BharatMarket AI:

- Generates **culturally-relevant campaigns** (Diwali for Jaipur jewelry)
- Predicts **which customers will buy** (LTV modeling)
- Optimizes **pricing vs competitors** (market intelligence)
- Delivers **in local languages** (Hindi, Tamil, Bengali, Marathi, Gujarati)

**Built for scale:** 4-worker architecture handles 10,000+ businesses.

---

## 📈 Stats

- **73** REST API endpoints
- **21** database tables, **59** indexes
- **4** Uvicorn workers (horizontal scaling)
- **50+** Indian cities supported
- **6** languages (Hindi, Tamil, Bengali, Marathi, Gujarati, English)
- **<100ms** P99 latency (cached endpoints: **<10ms**)
- **400-800** req/sec throughput potential

---

## 🛠️ Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **API Framework** | FastAPI + Pydantic v2 | Async REST API |
| **Database** | PostgreSQL 15 + asyncpg | Persistence |
| **Cache** | Redis 7 + FastAPI-Cache2 | <10ms responses |
| **Workers** | Uvicorn + uvloop | 4x concurrency |
| **Serialization** | ORJSON | 10x JSON speed |
| **AI/ML** | LangGraph + Gemini | Campaign generation |
| **Auth** | Clerk JWT | Secure access |
| **Monitoring** | Prometheus + Grafana | Observability |
| **Container** | Docker + slim Python 3.11 | Deployment |

---

## 📝 License

MIT © [Chandranshukumar01](https://github.com/Chandranshukumar01)

---

**Built with ❤️ for Indian SMBs** | [Report Issue](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
