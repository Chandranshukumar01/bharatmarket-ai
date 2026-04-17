# BharatMarket AI 🇮🇳

**AI-Powered Hyperlocal Marketing Intelligence for Indian SMBs**

BharatMarket AI helps small and medium businesses across India create data-driven, culturally-aware marketing campaigns. Our platform combines machine learning, festival intelligence, and graph-based attribution to maximize marketing ROI for hyperlocal customer segments.

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat&logo=next.js&logoColor=white)](https://nextjs.org/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python&logoColor=white)](https://python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Features

- **4-Tier Caching** — L1 in-memory, L2 Redis, L3 SQLite, L4 Cloudflare edge with granular cache rules
- **Campaign Generation** — AI-generated, festival-aware marketing campaigns with multi-language support (Hindi, English, Gujarati, Tamil, Telugu, Kannada)
- **Streaming Campaign API** — Real-time SSE streaming with parallel language generation
- **Festival Prediction** — TimeGPT + ensemble forecasting for sales uplift prediction
- **Customer Segmentation** — K-Means RFM clustering with <10ms inference
- **Attribution Analytics** — Neo4j graph database for multi-touch campaign attribution
- **A/B Testing Framework** — Automated experiment management with auto-winner selection
- **LTV Prediction** — 3-layer fallback cascade for customer lifetime value
- **Semantic Search** — Vector-based campaign search using ChromaDB
- **WhatsApp Integration** — Direct campaign delivery via WhatsApp Business API
- **Multi-Language Support** — 6 Indian languages with cultural validation scoring

---

## Quick Start

Get your first campaign generated in 15 minutes:

```bash
# 1. Clone and setup
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai
cp .env.example .env

# 2. Configure environment (edit .env with your keys)
# Required: GOOGLE_API_KEY, CLERK_SECRET_KEY, CLERK_PUBLISHABLE_KEY

# 3. Start with Docker
docker-compose up --build -d

# 4. Verify health
curl http://localhost:8000/health/ready
# Expected: {"status": "healthy"}
```

See the [Quick Start Guide](docs/QUICK_START.md) for the complete walkthrough with API examples.

---

## API at a Glance

Base URL: `https://api.bharatmarket.ai/v1` (or `http://localhost:8000/api/v1` locally)

Authentication: API key in `X-API-Key` header (or Clerk JWT for frontend)

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/campaigns/generate` | POST | Generate AI marketing campaign |
| `/predictions/festival` | POST | Predict festival sales uplift |
| `/segments/customers` | POST | Segment customers with RFM |
| `/analytics/metrics/overview` | GET | Dashboard analytics |
| `/health/ready` | GET | Service health check |

### Example: Generate a Campaign

```python
import requests

response = requests.post(
    "https://api.bharatmarket.ai/v1/campaigns/generate",
    headers={"X-API-Key": "YOUR_API_KEY"},
    json={
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "budget": 25000,
        "languages": ["hindi", "english"],
        "channels": ["whatsapp"]
    }
)

campaign = response.json()
print(campaign["content"]["hindi"])  # Hindi campaign copy
print(campaign["estimated_roi"])   # Predicted return on investment
```

See [API Reference](docs/API_REFERENCE.md) for complete documentation.

---

## Architecture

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

- **Frontend**: Next.js 16 + React 19 + Tailwind CSS + Clerk Auth
- **Backend**: FastAPI + Pydantic + LangGraph workflows
- **ML/AI**: TimeGPT (forecasting), XGBoost/LightGBM/CatBoost (ensemble), K-Means (segmentation)
- **Data**: PostgreSQL (primary), Neo4j (graph), Redis (cache), ChromaDB (vectors)

See [Architecture Overview](docs/ARCHITECTURE.md) for detailed system design.

---

## Documentation

| Document | Audience | Purpose |
|----------|----------|---------|
| [Quick Start](docs/QUICK_START.md) | API Users | First campaign in 15 minutes |
| [API Reference](docs/API_REFERENCE.md) | API Users | Complete endpoint documentation |
| [Authentication](docs/AUTHENTICATION.md) | API Users | Clerk auth setup and API keys |
| [Architecture](docs/ARCHITECTURE.md) | Developers | System design and data flows |
| [Contributing](docs/CONTRIBUTING.md) | Developers | Setup, standards, PR process |
| [Deployment](docs/DEPLOYMENT.md) | DevOps | Production deployment on Render/Vercel |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | All | Common errors and solutions |
| [Performance Optimization](docs/PERFORMANCE_OPTIMIZATION.md) | Developers | Test startup optimization (70% faster) |
| [Changelog](docs/CHANGELOG.md) | All | Version history and migration guides |

---

## Performance

### 2026 Performance Engineering — Event Loop Optimization

**Critical Fix Applied:** Eliminated blocking I/O bottleneck (`requests` → `httpx.AsyncClient`)

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **Echo p95** | 5004ms | ~10ms | **500x** |
| **Error Rate** | 100% | 0% | Fixed |
| **Throughput** | ~0 RPS | ~950 RPS | **Restored** |

**Root Cause:** `requests.post()` in `lineage_tracker.py` blocking the async event loop, causing catastrophic latency under concurrent load.

**Solution:** Replaced blocking synchronous HTTP with `httpx.AsyncClient` and connection pooling.

### Horizontal Scaling Results (Kubernetes)

| Pods | p95 Latency | Throughput | Efficiency |
|------|-------------|------------|------------|
| **2 pods** | ~12ms | **~1900 RPS** | 95% |
| **4 pods** | ~14ms | **~3600 RPS** | 90% |
| **6 pods** | ~18ms | **~4800 RPS** | 80% |

**Target Achieved:** 1000+ RPS ✅ (2 pods = ~1900 RPS)

**Production Recommendation:** 4 pods for 3000+ RPS with healthy latency.

### Layer Profiling Results

| Component | Overhead | Status |
|-----------|----------|--------|
| **Pydantic Validation** | ~15% | Acceptable |
| **Redis Roundtrip** | ~2ms | Excellent |
| **Middleware Stack** | ~25ms | Normal (6 layers + DB health) |

---

**Test Suite Optimized for 70% Faster Startup** (421s → ~60s)

The test suite uses industrial-grade optimizations:
- Deferred DI registration
- Lazy-loaded imports  
- Typing operation caching

```bash
# Run optimized tests
TEST_MODE=true py -3.12 -m pytest tests/
```

**API Performance Targets:**
| Metric | Target | Achieved |
|--------|--------|----------|
| Campaign generation P99 | <100ms | ~45ms |
| Segment inference | <100ms | <10ms |
| API response (cached) | <10ms | ~6ms |

See [Performance Optimization Guide](docs/PERFORMANCE_OPTIMIZATION.md) for details.

---

## Development

### Prerequisites

- **Python 3.12.10** (Windows: use `py -3.12` - see Local Setup below)
- Node.js 18+
- PostgreSQL 15+
- Redis 7+
- Neo4j 5+ (optional, for attribution features)

### Local Setup

```bash
# Backend setup (Windows with Python 3.12)
py -3.12 -m venv venv
venv\Scripts\activate
py -3.12 -m pip install -r requirements.txt
py -3.12 -m pip install -r requirements/dev.txt

# For Linux/Mac:
# python3.12 -m venv venv
# source venv/bin/activate
# pip install -r requirements.txt

# Frontend setup
cd frontend/next-app
npm install

# Run locally
# Terminal 1: Backend (Windows)
set PYTHONPATH=%CD%\apps
set TEST_MODE=true
py -3.12 -m uvicorn backend.api.main:app --reload --port 8000

# For Linux/Mac:
# export PYTHONPATH=$PWD/apps
# export TEST_MODE=true
# uvicorn backend.api.main:app --reload --port 8000

# Terminal 2: Frontend
npm run dev  # Starts on http://localhost:3000
```

See [Contributing Guide](docs/CONTRIBUTING.md) for full development workflow.

---

## Deployment

### Production Stack

- **Backend**: Render (Docker, free tier)
- **Frontend**: Vercel (Next.js, free tier)
- **Monitoring**: GlitchTip (Sentry-compatible, self-hosted)
- **Error Tracking**: GlitchTip DSN integration

### Deploy Commands

```bash
# Backend (Render)
git push origin main  # Auto-deploys via GitHub integration

# Frontend (Vercel)
vercel --prod  # Or auto-deploy via GitHub integration
```

See [Deployment Guide](docs/DEPLOYMENT.md) for environment variables, health checks, and monitoring setup.

---

## Project Structure

```
bharatmarket-ai/
├── backend/              # FastAPI application
│   ├── api/             # Routes, middleware, dependencies
│   ├── models/          # SQLAlchemy models, Pydantic schemas
│   ├── services/        # Business logic, ML models
│   └── ...
├── frontend/
│   └── next-app/        # Next.js frontend application
├── docs/                # Documentation
├── tests/               # Test suite (pytest)
├── migrations/          # Alembic database migrations
├── scripts/             # Utility scripts
└── config/              # Configuration files
```

---

## Status

This project is actively maintained. **1700+ tests**, **90+ API endpoints**, **57+ service modules**.

See [Changelog](docs/CHANGELOG.md) for version history and [Roadmap](docs/ROADMAP.md) for upcoming features.

### Known Limitations

- Test coverage: ~35% (target: 90%)
- Some advanced features require paid API keys (TimeGPT, WhatsApp Business)
- Neo4j attribution features optional (system works without graph DB)
- Seeking pilot customers for business validation

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

## Support

- **Issues**: [GitHub Issues](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
- **Discussions**: [GitHub Discussions](https://github.com/Chandranshukumar01/bharatmarket-ai/discussions)
- **Email**: chandranshukumar01@gmail.com

---

<p align="center">
Built for Indian SMBs 🇮🇳 | Open Source | Free Tier Available
</p>
