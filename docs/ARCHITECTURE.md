# Architecture Overview

> **System Classification:** Edge-Native Deterministic Inference System
>
> BharatMarket AI serves precomputed ML prediction outputs as static JSON shards
> from Vercel's Edge CDN, eliminating runtime AI dependency for the core prediction path.

---

## System Architecture

```
User Browser
    │
    │  POST /api/predictions/festival
    ▼
┌──────────────────────────────────────────────────┐
│              Vercel Edge Network                 │
│                                                  │
│  ┌─────────────────────────────────────────────┐ │
│  │  Next.js API Route (route.ts)               │ │
│  │                                             │ │
│  │  1. Normalize input (strip, lower, desuffix)│ │
│  │  2. Load city shard (O(1) file lookup)      │ │
│  │  3. Match key (O(1) JSON property access)   │ │
│  │  4. Scale revenue proportionally            │ │
│  │  5. Return with observability headers       │ │
│  └─────────────────────────────────────────────┘ │
│                                                  │
│  Cache: Browser (5 min) → CDN (1 hr) → SWR (24h)│
└──────────────────────────────────────────────────┘
    │
    │  Only if city/festival/business_type
    │  is NOT in precomputed dataset
    ▼
┌──────────────────────────────────────────────────┐
│         Render Backend (Fallback Only)            │
│                                                  │
│  FastAPI + Gemini AI + Prophet Time-Series       │
│  Multi-tier cache (L1 Memory / L2 Redis / L3 DB)│
│  Only serves unknown/dynamic queries             │
└──────────────────────────────────────────────────┘
```

### Why This Architecture

The system evolved through 10 engineering phases (A–J) from a standard FastAPI
backend to an edge-native system. The key insight:

> **The prediction dataset is finite and deterministic.**
> 65 cities × 27 festivals × 16 business types = 28,080 combinations.
> All of them can be precomputed offline.

This eliminated:
- Runtime AI inference (Gemini API calls)
- Backend compute dependency
- Database queries on the hot path
- Complex caching layers

**Result:** Latency dropped from **670ms → 15ms**. Backend dependency dropped to **0%**.

---

## Technology Stack

| Layer | Technology | Role |
|-------|-----------|------|
| **Edge API** | Next.js 16 (Vercel) | Primary serving path — O(1) static shard lookup |
| **Static Data** | JSON shards (2.42 MB) | 65 city files, 28,080 precomputed predictions |
| **Frontend** | React 19, Tailwind CSS | Dashboard UI |
| **Auth** | Clerk | JWT authentication (prediction routes are public) |
| **Backend** | FastAPI (Render) | Fallback only — unknown combos, dynamic queries |
| **AI/ML** | Gemini, Prophet | Used during offline precompute phase only |
| **Database** | PostgreSQL (Supabase) | Business data, campaigns, analytics |
| **Cache** | Redis (Upstash) | Backend L2 cache (fallback path only) |

---

## Data Flow: Festival Sales Prediction

### Hot Path (100% of known queries — ~15ms)

```
POST /api/predictions/festival
  { city: "mumbai", festival: "diwali", business_type: "jewelry" }

→ normalizeKey("mumbai")        = "mumbai"
→ normalizeFestival("diwali")   = "diwali"
→ buildLookupKey()              = "diwali:jewelry"
→ loadShard("mumbai")           = mumbai.json (38KB, cached in worker memory)
→ shard["diwali:jewelry"]       = { prediction, factors, confidence }
→ Scale by historical_avg_daily_sales / BASELINE
→ Return 200 with headers:
    X-Cache-Layer: edge-hit
    X-Latency-Ms: 0
    X-Lookup-Key: diwali:jewelry
    X-Dataset-Version: v1
```

### Cold Path (unknown combos only — <1% of traffic)

```
Shard lookup MISS
→ fetch(RENDER_BACKEND_URL/predictions/festival)
→ Gemini AI inference + Prophet time-series
→ Return 200 with X-Cache-Layer: backend-fallback
```

---

## Key Normalization Contract

The normalization logic is the **single most critical contract** in the system.
It must produce identical output in both Python (precompute) and TypeScript (edge serve).

| Operation | Python (`validators.py`) | TypeScript (`route.ts`) |
|-----------|-------------------------|------------------------|
| Basic normalize | `value.strip().lower()` | `value.trim().toLowerCase()` |
| Festival normalize | Strip → lower → remove `_YYYY` suffix → replace `_` with space | Same |
| Lookup key | `f"{festival}:{business_type}"` | `` `${festival}:${business_type}` `` |

**Cross-validated:** 6 test cases, 0 mismatches. Fuzz-tested with mixed case, year suffixes,
leading/trailing whitespace, and underscores.

---

## Precomputed Dataset

| Property | Value |
|----------|-------|
| Cities | 65 (all major Indian cities) |
| Festivals | 27 (Diwali, Holi, Eid, Christmas, regional festivals...) |
| Business types | 16 (retail, food, jewelry, textiles, electronics...) |
| Total combinations | **28,080** |
| Total shards | 65 JSON files + 1 manifest |
| Total size | **2.42 MB** |
| Average shard | ~38 KB (432 keys each) |
| Precompute time | ~48 seconds |
| Precompute script | `scripts/precompute_shards.py` |

Source of truth for all valid inputs: `apps/backend/domain/validators.py`

---

## Caching Strategy

| Layer | Scope | TTL | Effect |
|-------|-------|-----|--------|
| **Browser** | Per-user | `max-age=300` (5 min) | Repeat request = 0ms |
| **Vercel CDN** | Per-region | `s-maxage=3600` (1 hr) | Regional edge cache |
| **SWR** | Global | `stale-while-revalidate=86400` (24 hr) | Serve stale instantly, refresh in background |
| **Worker Memory** | Per-instance | Application lifetime | Hot shards preloaded on first request |

> **Note:** Vercel CDN cache is region-segmented. First request per region is a MISS
> (served from static file on serverless function, still ~15ms). Cache eviction on
> low-traffic keys is best-effort, but static file fallback ensures consistent latency.

---

## Observability

Every edge response includes diagnostic headers:

```http
X-Cache-Layer: edge-hit | edge-miss | backend-fallback | error
X-Cache-Shard: mumbai
X-Lookup-Key: diwali:jewelry
X-Latency-Ms: 0
X-Dataset-Version: v1
Cache-Control: public, max-age=300, s-maxage=3600, stale-while-revalidate=86400
```

---

## Performance (Validated May 5, 2026)

| Metric | Value | Method |
|--------|-------|--------|
| p50 latency | **15.6 ms** | 20-hit consistency test |
| p95 latency | **28.8 ms** | 20-hit consistency test |
| Edge hit rate | **100%** | 1,000 random valid combos, backend offline |
| Full coverage | **100%** | 2,000 sampled combos, all resolved at edge |
| Backend dependency | **0%** | Kill-the-backend test (1,000 requests) |
| Abuse rejection | **100%** | 500 garbage inputs rejected with 400 |

---

## Design Decisions

### Why Edge-First Instead of Backend Optimization

| Approach | Latency | Complexity | Cost |
|----------|---------|------------|------|
| Optimize FastAPI (more workers, ORJSON) | ~670ms p50 | High (event loop tuning) | Render paid tier |
| Add Redis precompute | ~100ms p50 | Medium | Upstash limits |
| **Static Edge shards** | **~15ms p50** | **Low** | **Free tier** |

The dataset is finite (28,080 combos). Precomputing eliminates runtime AI entirely.

### Why Sharding by City Instead of One File

- One file = 57MB (exceeds Vercel serverless limits)
- 65 shards = ~38KB each (fits in worker memory, loads in <1ms)

### Why POST Instead of GET for Predictions

- Predictions require `historical_avg_daily_sales` for proportional scaling
- Body payload is cleaner than query string for 4+ parameters
- Cache-Control headers still work (CDN caches POST responses with `s-maxage`)

---

## Security

- **Public routes:** `/api/predictions/*` (serves static precomputed data)
- **Protected routes:** All other API routes (Clerk JWT required)
- **Input validation:** Max 64 chars for city/business_type, 128 for festival
- **Abuse protection:** Empty/missing fields → 400, oversized input → 400

---

## Reality Boundaries & System Limits

While the Edge-Native architecture provides immense speed and cost savings, it fundamentally trades flexibility for performance. Senior engineers should be aware of the following explicit constraints:

1. **Finite Dataset Constraint:** This architecture ONLY works because the domain is bounded (28,080 combos). It cannot scale to infinite, dynamic user inputs (e.g., free-text searches).
2. **Precompute Delay:** Adding a new city or festival requires a full re-run of the offline precompute script. It is not real-time.
3. **Not Suitable for Generative Tasks:** This handles deterministic *predictions*. Real-time, streaming generative AI (like campaign copy generation) still requires the Render backend.
4. **Backend Still Required:** The backend is not dead; it is merely off the hot-path. Custom inputs, unknown combinations, user authentication states, and long-tail analytics still hit the FastAPI server.

---

## Further Reading

- [Edge API Reference](EDGE_API.md) — Endpoint documentation
- [Benchmarks](BENCHMARKS.md) — Load test results and proof
- [Design Decisions](DECISIONS.md) — ADR-style decision records
- [Changelog](CHANGELOG.md) — Version history
- [Deployment](DEPLOYMENT.md) — How to deploy
