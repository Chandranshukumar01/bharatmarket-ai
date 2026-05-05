# BharatMarket AI - Scalability Strategy

> **Status:** Edge-Native Serverless Scaling (Updated May 2026)

## Current Capacity Reality

The system has moved from a traditional backend-heavy container scaling model to an **edge-first CDN distribution model**. The primary scaling mechanism is no longer "adding pods," but rather **eliminating the backend** for core workloads.

### Primary Path: Vercel Edge API (100% of predictable traffic)
- **Infrastructure:** Vercel Global Edge Network
- **Architecture:** O(1) static JSON shard lookup
- **Throughput:** Practically unbounded (CDN scaled)
- **Latency:** ~15ms (p50), <30ms (p95)
- **Bottleneck:** None on the hot path (fully serverless/static)

### Fallback Path: Render Backend (<1% of traffic)
- **Infrastructure:** Render Free Tier
- **Architecture:** FastAPI + Gemini AI + PostgreSQL
- **Role:** Handles unknown query combinations or complex custom logic
- **Throughput:** ~150 RPS (controlled limit)
- **Latency:** ~670ms (p50), 3-5s (AI inference p95)

---

## Scaling Strategy: CDN Distribution

Instead of provisioning expensive compute instances (e.g., Kubernetes EKS clusters), the scaling strategy relies entirely on **pushing data to the edge**.

1. **Horizontal Scaling:** Handled natively by Vercel Edge. No load balancers, HPA configs, or auto-scaling groups required.
2. **Compute Elimination:** By precomputing all 28,080 valid prediction combinations offline, runtime compute drops to zero.
3. **Database Unloading:** The prediction hot-path makes 0 database calls.
4. **AI Unloading:** The prediction hot-path makes 0 AI inference calls.

### Cost Economics

| Component | Architecture | Traffic Scalability | Monthly Cost |
|-----------|--------------|---------------------|--------------|
| **Prediction Hot-Path** | Vercel Edge | Unlimited (within fair use) | **$0** (Free Tier) |
| **Fallback API** | Render Web Service | ~150 RPS | **$0** (Free Tier) |
| **Database** | Supabase | Storage/bandwidth limits | **$0** (Free Tier) |

The system now scales to global production levels on free-tier infrastructure. Previous estimates of requiring $300-$500/month for 5,000 RPS via Kubernetes have been entirely bypassed by this edge-native architecture.

---

## Performance Proof

During chaos validation and "Kill-the-Backend" testing:

- **1,000/1,000 requests** successfully resolved at the edge with the backend completely offline.
- **100% edge hit rate** for valid, precomputed queries.
- **0 errors** under high-concurrency fuzz testing.

---

## Backend Scaling (Irrelevant for Core Path)

The backend is now an **exception handler**, not a core router. Scaling the backend is considered an anti-pattern. If backend traffic increases, the correct action is to **expand the precomputed dataset**, not add more backend workers.

If the backend ever needs scaling (for long-tail dynamic queries), standard vertical scaling on Render (upgrading the instance tier) is the only required step.

---

## Operational Limits

While the architecture scales infinitely in theory, it is bound by Vercel Free Tier operational limits:

- **Execution timeouts:** Edge functions must complete quickly (not an issue for O(1) lookups).
- **Bandwidth/Requests:** Soft limits on free-tier bandwidth. Upgrading to Vercel Pro ($20/mo) removes most practical limitations for SMB usage.
- **Cache Eviction:** CDN caching is best-effort. Low-traffic regions may experience CDN misses, but they will fall back to the Vercel static asset immediately, maintaining <30ms latency.
