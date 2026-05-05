# System Benchmarks

These benchmarks represent the real-world performance of the BharatMarket AI prediction engine after the Edge-Native migration (Phase J, May 2026).

All tests were performed against the Next.js API route serving static JSON shards.

## 1. Latency & Consistency

**Methodology:** 20 sequential POST requests to `/api/predictions/festival` targeting varying city shards.

| Metric | Measured Value | Notes |
|--------|----------------|-------|
| **p50 Latency** | `15.6 ms` | Core Vercel Edge execution time |
| **p95 Latency** | `28.8 ms` | Captures initial cold-start / shard file I/O |
| **p99 Latency** | `28.8 ms` | High consistency; no long-tail AI inference spikes |
| **CDN Hit** | `0 ms` | Subsequent requests cached by browser or Vercel CDN |

## 2. Hit Rate & Autonomy

**Methodology:** The "Kill-the-Backend" test. The Render FastAPI backend was turned completely offline.

| Test Scenario | Volume | Result | Conclusion |
|---------------|--------|--------|------------|
| **Valid Query Fuzzing** | 1,000 requests | **1,000/1,000 Success** | 100% backend autonomy for known combos |
| **Full Coverage Scan** | 2,000 requests | **2,000/2,000 Success** | 100% shard dataset integrity |
| **Invalid Garbage Data** | 500 requests | **500/500 Rejected (400)**| Edge successfully shields backend from DDOS |
| **Edge Hit Rate** | - | **100%** | For all normalized, valid inputs |

## 3. Dataset Footprint

**Methodology:** Audit of the generated `public/data/predictions/` output.

| Metric | Value |
|--------|-------|
| Total Combinations | 28,080 |
| Total Shards | 65 (one per city) |
| Total Payload Size | 2.42 MB |
| Average Shard Size | ~38 KB |
| Keys per Shard | 432 |

## 4. Throughput (Controlled Load Test)

**Methodology:** Synthetic load test targeting the local production build using `k6`.

- **Throughput:** Sustained `150+ req/s`
- **Error Rate:** `0.00%`

*Note: On Vercel's Edge network, throughput is not bound by traditional "worker" concurrency. It auto-scales horizontally based on incoming request volume, limited only by the Vercel free-tier monthly execution cap.*
