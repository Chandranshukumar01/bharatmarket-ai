# State Control Audit

This document tracks global singletons, shared caches, and module-level state that represent severe risks for ghost bugs or variable leakage across requests.

## Component: `backend.utils.async_singleflight.AsyncSingleflight`
- **Type**: Hardened Distributed Coalescing Primitive.
- **Risk**: Low (Resolved). Hardened via generation-aware coalescing and grace windows.
- **Fix Status**: FIXED (13/13 test pass). Architecture now uses anyio symmetric yields and monotonic timing.

## Component: `backend.services.prediction_cache.PredictionCache`
- **Type**: Application-wide Cache with Semantic Similarity.
- **Risk**: Low (Hardened). Stampede risk mitigated via Scoped Singleflight. 
- **Fix Status**: FIXED (3/3 hardened tests pass). Implemented regex-based canonicalization and decoupled semantic storage from Redis for high-availability.

*(Add new stateful singletons or memory structures here when identified during debugging)*
