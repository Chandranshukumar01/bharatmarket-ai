# Performance Optimization

> **Status:** O(1) Edge Resolution (Updated May 2026)

This document tracks the evolution of performance optimization in BharatMarket AI,
culminating in the elimination of runtime compute via edge-native shards.

## Before vs. After: The O(1) Leap

Instead of optimizing the backend compute, we eliminated it from the hot path entirely.

| Metric | Pre-Edge (FastAPI Backend) | Post-Edge (Vercel API Route) | Improvement |
|--------|----------------------------|------------------------------|-------------|
| **p50 Latency (Warm)** | ~670 ms | **~15 ms** | **~45× faster** |
| **p95 Latency (Cold)** | ~8,000 ms (AI inference) | **<30 ms** | **~266× faster** |
| **Edge Cache Hit** | N/A (Server route) | **0 ms** | Instant |
| **Backend Load** | 100% of traffic | **0%** (Fallback only) | Eliminated |
| **Compute Complexity**| O(N) fuzzy search + AI | **O(1)** static JSON lookup | Mathematically optimal |

## Why O(1) Beats Optimization

Prior to May 2026, extensive effort was spent optimizing the FastAPI backend (detailed below).
While these micro-optimizations improved throughput (e.g., test startup dropped from 421s to 60s,
and ORJSON serialization reduced overhead), they were fundamentally constrained by the ASGI
event loop and Python runtime overhead.

The breakthrough realized that **removing compute is infinitely faster than optimizing compute.**

By observing that our domain space was finite (28,080 valid combinations of city, festival,
and business type), we transformed a computational problem into a storage problem. The entire
AI output dataset is generated offline and pushed to the Edge CDN as 2.42MB of static JSON shards.

## Performance Validation Proof

During the final Ground Truth chaos validation:
- **1,000 sequential hits** to the edge API completed perfectly with the backend completely turned off.
- **Latency consistency** proved a p50 of 15.6ms and a p95 of 28.8ms across 20-hit bursts.
- **Cache headers** confirmed 0ms subsequent delivery via browser and CDN caching.

---

## Historical Archive: Backend Optimization (March 2026)
*(This section applies ONLY to the backend fallback path)*

### 1. Test Startup Optimization
Reduced test collection time from **421s to ~60s** (70% improvement) by deferring DI registration,
lazy-loading singletons, and caching typing operations.

### 2. Semantic Cache Hardening
Replaced O(N) fuzzy matching in the L2 cache with O(1) canonical hash buckets, eliminating
CPU spikes during cache miss cascades.

### 3. Serialization Bypass
Replaced Pydantic serialization with `ORJSONResponse` on the hot path, completely bypassing
FastAPI's default response validation overhead and reducing event-loop saturation.

### 4. 4-Tier Caching Architecture
- **L1** (In-memory Python dict)
- **L2** (Redis 7)
- **L3** (SQLite on-disk)
- **L4** (Cloudflare/Vercel CDN)
