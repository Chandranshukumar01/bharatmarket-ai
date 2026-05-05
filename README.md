# BharatMarket AI 🇮🇳

**Edge-native deterministic inference system replacing runtime AI with precomputed CDN delivery.**

[![Next.js](https://img.shields.io/badge/Next.js-14-000000?style=flat&logo=next.js&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Production_Ready-success.svg)](#)

BharatMarket AI provides sub-20ms marketing predictions for Indian SMBs. Instead of relying on expensive, slow, real-time AI inference, we precompute the entire bounded domain of predictions offline and serve them as O(1) static JSON shards directly from the Vercel Edge network.

---

## ⚡ 15ms Predictions (Zero Backend)

The core product requires **zero backend compute** and **zero AI API calls** at request time. 

```
User Request
    │  POST /api/predictions/festival
    ▼
[ Vercel Edge Network ]
    │  1. Normalize input (mumbai, diwali, jewelry)
    │  2. Load 38KB city shard into memory (O(1))
    │  3. Lookup exact prediction key (O(1))
    ▼
[ 15.6ms Response ]
```

### Verified Benchmarks (May 2026)

| Metric | Result | Meaning |
|--------|--------|---------|
| **Latency (p50)** | `15.6 ms` | Real-time UX. |
| **Edge Hit Rate** | `100%` | For all known queries. |
| **Backend Dependency** | `0%` | Hot-path works even if backend is offline. |
| **Dataset Size** | `2.42 MB` | 28,080 precomputed combinations across 65 shards. |

*(For benchmark proof and load test reports, see [docs/BENCHMARKS.md](docs/BENCHMARKS.md)).*

---

## 🚀 Quick API Example

Generate a prediction instantly via the Vercel Edge Route:

```bash
curl -X POST https://your-domain.com/api/predictions/festival \
  -H "Content-Type: application/json" \
  -d '{
    "city": "mumbai",
    "festival": "diwali",
    "business_type": "jewelry",
    "historical_avg_daily_sales": 75000
  }'
```

**Response (Instant Edge Hit):**
```json
{
  "city": "mumbai",
  "festival": "diwali",
  "business_type": "jewelry",
  "prediction": {
    "uplift_percent": 45.2,
    "expected_revenue": 108900
  },
  "confidence": 0.92,
  "_source": "edge_static"
}
```
*Note the observability headers returned on every request (e.g., `x-cache-layer: edge-hit`).*

---

## 📚 Documentation

The `docs/` folder contains exactly what you need to understand, run, and scale this system. No fluff.

### Core Architecture
- **[System Overview](docs/SYSTEM_OVERVIEW.md)** — What this is and why it exists.
- **[Architecture](docs/ARCHITECTURE.md)** — Edge-first mechanics and fallback flow.
- **[Decisions (ADR)](docs/DECISIONS.md)** — Why we abandoned runtime AI for static JSON shards.

### Engineering & Usage
- **[Quick Start](docs/QUICK_START.md)** — Spin up the Edge API in 5 minutes.
- **[Edge API](docs/EDGE_API.md)** — Documentation for the core O(1) prediction endpoint.
- **[Fallback API Reference](docs/API_REFERENCE.md)** — Documentation for the 90+ legacy/admin backend endpoints.
- **[Scalability Strategy](docs/SCALABILITY.md)** — Why CDN distribution beats Kubernetes pod scaling.

---

## 🛠️ Fallback Backend

While the hot-path prediction engine is 100% serverless edge compute, the repository includes a comprehensive **FastAPI + PostgreSQL** backend (located in `apps/backend`).

This backend is treated as a **fallback layer** and is responsible for:
1. Handling unknown query combinations (dynamic fallback).
2. Generating the offline datasets via LangGraph and Prophet.
3. Complex admin features (e.g., K-Means customer segmentation, multi-touch attribution via Neo4j).

If your goal is just to serve predictions, you **do not** need to deploy the backend.

---

<p align="center">
Built for Indian SMBs 🇮🇳 | Open Source | Runs on Free Tier
</p>
