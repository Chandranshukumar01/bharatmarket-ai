# Architecture Decisions

This document logs the critical architectural decisions that shaped BharatMarket AI's current Edge-Native system.

## 1. Why Edge-First over Backend Optimization?

**Context:** The FastAPI backend was suffering from high p95 latency (~4.8s) during AI inference, and even cached responses were bottlenecked by the ASGI event loop and Render free-tier CPU constraints.

**Decision:** We abandoned backend optimization in favor of moving all predictable traffic to the Vercel Edge.

**Rationale:**
- Optimizing Python code has a ceiling; eliminating the Python execution path does not.
- The Vercel Edge Runtime provides sub-20ms global execution.
- By moving the logic to the edge, the backend becomes purely an exception handler, immune to traffic spikes.

## 2. Why Precompute instead of Runtime AI?

**Context:** Using Gemini API + Prophet at runtime meant every new combination cost money (API tokens) and time (seconds of latency).

**Decision:** We transitioned to a 100% offline precompute model for core combinations.

**Rationale:**
- The dataset is bounded. There are exactly 28,080 valid combinations of (65 cities × 27 festivals × 16 business types).
- AI outputs for these variables change slowly (seasonally), not hourly.
- Precomputing all 28,080 combinations takes <1 minute offline, costs a fraction of a cent in batch tokens, and completely eliminates runtime AI dependency.

## 3. Why Static JSON Shards instead of Redis?

**Context:** Once precomputed, the data needed to be stored. We initially considered pushing it to Upstash Redis.

**Decision:** We chose to write the data to static `.json` files grouped by city (shards), and deployed them directly with the Next.js frontend to Vercel.

**Rationale:**
- Redis introduces network I/O. A network hop from Vercel to Upstash costs 20-50ms.
- Reading a local static JSON file on the Vercel Edge environment takes <1ms.
- A single 2.42MB JSON file exceeds Vercel limits, but splitting it into 65 city-specific shards (38KB each) ensures instantaneous memory loading without breaking platform limits.
- JSON shards require zero infrastructure, zero maintenance, and cost $0.

## 4. Why Strict Key Normalization?

**Context:** Unpredictable user inputs (`"  Diwali_2024  "`, `"mumbai"`, `"MUMBAI"`) caused cache misses, forcing the system to fall back to the backend.

**Decision:** We instituted a strict, single-source-of-truth normalization contract across both Python and TypeScript.

**Rationale:**
- To achieve O(1) lookups, the requested key must hash identically to the precomputed key.
- The `normalizeFestival` and `normalizeKey` functions guarantee that any variations of the same intent resolve to the exact same JSON object property, achieving a 100% hit rate for valid data.
