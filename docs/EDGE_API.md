# Edge Prediction API

This is the primary product interface for BharatMarket AI. It resolves 100% of predictable queries at the Edge without hitting the backend.

## Endpoint

`POST /api/predictions/festival`

**Environment:** Next.js Route Handler (Edge Runtime)

## Request

**Content-Type:** `application/json`

### Parameters

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `city` | string | Yes | The target city (e.g., "Mumbai"). Max 64 chars. |
| `festival` | string | Yes | The festival (e.g., "Diwali", "Holi"). Max 128 chars. |
| `business_type` | string | Yes | The business category (e.g., "Jewelry", "Retail"). Max 64 chars. |
| `historical_avg_daily_sales` | number | No | Used to scale the baseline percentage into an absolute currency amount. Defaults to `50000`. |

### Example Request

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

## Response

### Example Response (200 OK)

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
  "factors": [
    "High historical engagement in Mumbai during Diwali",
    "Jewelry sector peaks during festive season"
  ],
  "_source": "edge_static"
}
```

## Observability Headers

Every response includes diagnostic headers indicating exactly how the request was served.

| Header | Possible Values | Meaning |
|--------|----------------|---------|
| `X-Cache-Layer` | `edge-hit`, `edge-miss`, `backend-fallback`, `error` | `edge-hit` means the shard was found and served instantly. `backend-fallback` means the key was unknown and routed to the Render API. |
| `X-Cache-Shard` | e.g., `mumbai` | The name of the JSON shard file loaded into memory. |
| `X-Lookup-Key` | e.g., `diwali:jewelry` | The normalized key used for O(1) lookup within the shard. |
| `X-Latency-Ms` | e.g., `0`, `15` | The processing time inside the Vercel function. |
| `X-Dataset-Version` | e.g., `v1` | The version of the precomputed dataset currently deployed. |
| `X-Vercel-Cache` | `HIT`, `MISS`, `STALE` | Injected by Vercel's CDN. `HIT` means 0ms latency. |

## Caching Behavior

The endpoint utilizes a 3-tier caching strategy:
1. **Browser Cache:** `max-age=300` (5 minutes)
2. **CDN Cache:** `s-maxage=3600` (1 hour)
3. **Stale-While-Revalidate:** `86400` (24 hours)

If you repeat the exact same request within 1 hour, Vercel will serve it from the regional Edge CDN in 0ms, bypassing the function execution entirely.
