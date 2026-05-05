# API Reference

Complete documentation for all BharatMarket AI API endpoints.

**Version:** 2.0.0 (Edge-Native)
**Last Updated:** May 5, 2026
**Total Endpoints:** 90+

> 🚀 **EDGE API (Core Product):** For the primary, 15ms sub-latency prediction endpoint (Vercel Edge), please see **[EDGE_API.md](EDGE_API.md)**. 
> The prediction endpoint listed below under `/predictions/festival` is the *backend fallback* equivalent.

---

## Fallback / Backend APIs (Render)

**Base URL:** `http://localhost:8000/api/v1` (local) or `https://api.bharatmarket.ai/v1` (production fallback)
**Authentication:** API key in `X-Api-Key` header or Clerk JWT token

---

## Campaigns

### POST /campaigns/generate

Generate an AI-powered marketing campaign tailored to city, business type, and festival.

#### Request

```json
{
  "city": "jaipur",
  "business_type": "jewelry",
  "festival": "dhanteras_2024",
  "budget": 25000,
  "languages": ["hindi", "english"],
  "channels": ["whatsapp", "sms"],
  "tone": "festive"
}
```

#### Parameters

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `city` | string | Yes | Target city (e.g., jaipur, lucknow, surat) |
| `business_type` | string | Yes | Business category (jewelry, textiles, electronics) |
| `festival` | string | Yes | Festival identifier (e.g., diwali_2024, dhanteras_2024) |
| `budget` | number | Yes | Campaign budget in INR (1 - 1,000,000) |
| `languages` | array | No | Target languages, max 4 (default: ["hindi"]) |
| `channels` | array | No | Marketing channels, max 2 (default: ["whatsapp", "sms"]) |
| `tone` | string | No | Campaign tone: traditional, modern, urgent, balanced |

#### Response

```json
{
  "campaign_plan": {
    "timeline": {
      "pre_festival_days": 7,
      "festival_day": "2024-11-01",
      "post_festival_followup": 2
    },
    "budget_allocation": {
      "digital_ads": 0.6,
      "in_store_promotions": 0.3,
      "customer_retention": 0.1
    }
  },
  "templates": {
    "whatsapp": {
      "hindi": "धनतेरस पर सोने की खरीदारी...",
      "english": "This Dhanteras, celebrate with exclusive jewelry offers..."
    },
    "sms": {
      "hindi": "धनतेरस की बधाई...",
      "english": "Dhanteras greetings..."
    }
  },
  "cultural_validation": {
    "score": 0.92,
    "checks_passed": ["festival_relevance", "city_localization", "language_appropriateness"],
    "warnings": [],
    "details": {
      "festival_relevance": true,
      "city_localization": true,
      "language_appropriateness": true,
      "tone_consistency": true
    }
  },
  "expected_roi": {
    "predicted": 2.5,
    "confidence": 0.85,
    "basis": "LangGraph workflow output"
  }
}
```

#### Errors

| Code | Meaning | Resolution |
|------|---------|------------|
| 400 | Invalid parameters | Check city, festival, business_type are valid values |
| 401 | Authentication failed | Verify API key or JWT token |
| 429 | Rate limit exceeded | Wait and retry; check Retry-After header |
| 500 | Generation failed | Retry; if persistent, check server logs |

---

### POST /campaigns/generate/stream

Stream campaign generation results using Server-Sent Events (SSE). Ideal for real-time UI updates.

#### Request

Same as `/campaigns/generate`

#### Response (SSE)

```
data: {"language": "hindi", "status": "success", "data": {...}}

data: {"language": "english", "status": "success", "data": {...}}

event: done
data: {}
```

---

### GET /campaigns/templates

List available campaign templates.

#### Response

```json
{
  "templates": [
    {
      "id": "festive_discount",
      "name": "Festive Discount",
      "channels": ["whatsapp", "sms"],
      "description": "Traditional festival promotion with percentage discount"
    }
  ]
}
```

---

## Predictions

### POST /predictions/festival

Predict sales uplift for a specific festival using TimeGPT + ensemble models.

#### Request

```json
{
  "city": "jaipur",
  "business_type": "jewelry",
  "festival": "dhanteras_2024",
  "historical_avg_daily_sales": 50000,
  "historical_series": [
    {"ds": "2024-10-01", "y": 45000},
    {"ds": "2024-10-02", "y": 47000}
  ]
}
```

#### Parameters

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `city` | string | Yes | Target city |
| `business_type` | string | Yes | Business category |
| `festival` | string | Yes | Festival ID |
| `historical_avg_daily_sales` | number | Yes | Baseline daily sales in INR |
| `historical_series` | array | No | Time series data for TimeGPT (max 730 days) |

#### Response

```json
{
  "prediction": {
    "uplift_percent": 45.5,
    "predicted_sales": 72750,
    "baseline": 50000,
    "festival_peak_day": "2024-11-01"
  },
  "factors": {
    "festival_multiplier": 1.35,
    "city_tier_boost": 1.10,
    "category_seasonality": 1.05
  },
  "comparison": {
    "vs_last_year": 0.12,
    "vs_category_average": 0.23
  },
  "confidence": 0.87,
  "model_used": "timegpt_ensemble"
}
```

---

### GET /predictions/festivals/{city}

Get upcoming festivals for a city with prediction metadata.

#### Response

```json
{
  "city": "jaipur",
  "festivals": [
    {
      "id": "diwali_2024",
      "name": "Diwali",
      "date": "2024-11-01",
      "expected_uplift": "high"
    },
    {
      "id": "dhanteras_2024",
      "name": "Dhanteras",
      "date": "2024-10-29",
      "expected_uplift": "very_high"
    }
  ]
}
```

---

### POST /predictions/batch-predict

Batch prediction for multiple cities.

#### Request

```json
{
  "cities": ["jaipur", "lucknow", "surat"],
  "festival": "diwali_2024"
}
```

---

## Segments

### POST /segments/customers

Segment customers using K-Means RFM clustering.

#### Request

```json
{
  "business_id": "jewelry_store_001",
  "features": ["recency", "frequency", "monetary", "city_tier", "festival_engagement"],
  "n_clusters": 5
}
```

#### Response

```json
{
  "segments": [
    {
      "id": 0,
      "name": "Champions",
      "size": 150,
      "avg_recency_days": 5,
      "avg_frequency": 8.5,
      "avg_monetary": 45000,
      "characteristics": "High value, recent, frequent buyers"
    },
    {
      "id": 1,
      "name": "At Risk",
      "size": 80,
      "avg_recency_days": 90,
      "avg_frequency": 2.1,
      "avg_monetary": 15000,
      "characteristics": "Previously valuable, now inactive"
    }
  ],
  "inference_time_ms": 12,
  "total_customers": 1000
}
```

---

### GET /segments/{business_id}/distribute

Get segment distribution for a business.

#### Response

```json
{
  "business_id": "jewelry_store_001",
  "distribution": {
    "Champions": 0.15,
    "Loyal": 0.25,
    "Potential": 0.30,
    "At Risk": 0.20,
    "Lost": 0.10
  },
  "last_updated": "2024-03-15T10:30:00Z"
}
```

---

## Analytics

### GET /analytics/metrics/overview

Get dashboard overview metrics.

#### Response

```json
{
  "total_predictions": 1247,
  "total_campaigns_generated": 856,
  "avg_cultural_safety_score": 0.89,
  "avg_prediction_accuracy": 0.84,
  "top_cities": ["jaipur", "lucknow", "surat"],
  "top_business_types": ["jewelry", "textiles", "electronics"],
  "period": "last_30_days"
}
```

---

### GET /analytics/campaigns/{campaign_id}

Get detailed analytics for a specific campaign.

#### Response

```json
{
  "campaign_id": "jaipur_dhanteras_2024_jewelry",
  "generated_at": "2024-10-25T08:15:30Z",
  "metrics": {
    "views": 1250,
    "clicks": 340,
    "conversions": 45,
    "ctr": 0.272,
    "conversion_rate": 0.132
  },
  "cultural_validation": {
    "score": 0.92,
    "checks": {
      "festival_relevance": true,
      "city_localization": true,
      "language_appropriateness": true
    }
  }
}
```

---

## Attribution

### POST /attribution/touchpoints

Record a customer touchpoint for attribution analysis.

#### Request

```json
{
  "customer_id": "cust_12345",
  "campaign_id": "jaipur_diwali_2024",
  "channel": "whatsapp",
  "action": "click",
  "timestamp": "2024-10-28T14:30:00Z"
}
```

---

### GET /attribution/journey/{customer_id}

Get customer journey with attribution.

#### Response

```json
{
  "customer_id": "cust_12345",
  "touchpoints": [
    {
      "campaign_id": "jaipur_diwali_2024",
      "channel": "whatsapp",
      "action": "sent",
      "timestamp": "2024-10-28T09:00:00Z",
      "attribution_weight": 0.3
    },
    {
      "campaign_id": "jaipur_diwali_2024",
      "channel": "whatsapp",
      "action": "click",
      "timestamp": "2024-10-28T14:30:00Z",
      "attribution_weight": 0.4
    },
    {
      "campaign_id": "in_store_visit",
      "channel": "pos",
      "action": "purchase",
      "timestamp": "2024-10-30T11:00:00Z",
      "attribution_weight": 0.3
    }
  ],
  "conversion_path": ["awareness", "consideration", "conversion"]
}
```

---

## History

### GET /history/campaigns

Get campaign generation history.

#### Query Parameters

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `limit` | integer | 50 | Max records to return |
| `offset` | integer | 0 | Pagination offset |
| `city` | string | - | Filter by city |
| `business_type` | string | - | Filter by business type |

#### Response

```json
{
  "items": [
    {
      "id": "camp_abc123",
      "city": "jaipur",
      "business_type": "jewelry",
      "festival": "dhanteras_2024",
      "generated_at": "2024-10-25T08:15:30Z",
      "languages": ["hindi", "english"]
    }
  ],
  "total": 856,
  "limit": 50,
  "offset": 0
}
```

---

### GET /history/predictions

Get prediction history.

---

## Search

### POST /search/campaigns

Semantic search across generated campaigns.

#### Request

```json
{
  "query": "gold jewelry offers for festivals",
  "filters": {
    "city": "jaipur",
    "festival": "diwali",
    "language": "hindi"
  },
  "limit": 10
}
```

#### Response

```json
{
  "results": [
    {
      "campaign_id": "jaipur_diwali_2024_jewelry_001",
      "score": 0.94,
      "preview": {
        "city": "jaipur",
        "festival": "diwali_2024",
        "business_type": "jewelry",
        "content_excerpt": "सोने के आभूषण पर विशेष छूट..."
      }
    }
  ],
  "total_results": 45,
  "query_time_ms": 150
}
```

---

## Health & System

### GET /health/ready

Check if the service is ready to accept requests.

#### Response

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "services": {
    "database": "connected",
    "redis": "connected",
    "neo4j": "connected"
  },
  "timestamp": "2024-03-15T10:30:00Z"
}
```

---

### GET /health/live

Kubernetes liveness probe endpoint.

#### Response

```json
{
  "status": "alive"
}
```

---

## Webhooks

### POST /webhooks/register

Register a webhook for campaign events.

#### Request

```json
{
  "url": "https://your-app.com/webhook/bharatmarket",
  "events": ["campaign.created", "campaign.sent"],
  "secret": "your_webhook_secret"
}
```

#### Response

```json
{
  "webhook_id": "wh_abc123",
  "url": "https://your-app.com/webhook/bharatmarket",
  "events": ["campaign.created", "campaign.sent"],
  "status": "active",
  "created_at": "2024-03-15T10:30:00Z"
}
```

---

## Authentication

Most endpoints require authentication via one of:

### API Key

```bash
curl -H "X-API-Key: your_api_key_here" \
  https://api.bharatmarket.ai/v1/campaigns/generate
```

### Clerk JWT

```bash
curl -H "Authorization: Bearer YOUR_CLERK_JWT" \
  https://api.bharatmarket.ai/v1/campaigns/generate
```

---

## Rate Limiting

API requests are rate-limited per API key:

| Tier | Requests/minute | Burst |
|------|-------------------|-------|
| Free | 60 | 10 |
| Pro | 300 | 50 |
| Enterprise | 1000 | 200 |

Rate limit headers are included in responses:

```
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 45
X-RateLimit-Reset: 1710504000
```

---

## Error Codes

### HTTP Status Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 400 | Bad Request — invalid parameters |
| 401 | Unauthorized — missing/invalid auth |
| 403 | Forbidden — insufficient permissions |
| 404 | Not Found — resource doesn't exist |
| 429 | Too Many Requests — rate limited |
| 500 | Internal Server Error |
| 503 | Service Unavailable — try again later |

### Error Response Format

```json
{
  "error": {
    "code": "INVALID_CITY",
    "message": "The specified city is not supported",
    "details": {
      "provided": "invalidcity",
      "valid_options": ["jaipur", "lucknow", "surat"]
    },
    "request_id": "req_abc123"
  }
}
```

---

## SDK Examples

### Python

```python
import requests

class BharatMarketClient:
    def __init__(self, api_key, base_url="https://api.bharatmarket.ai/v1"):
        self.api_key = api_key
        self.base_url = base_url
    
    def generate_campaign(self, city, business_type, festival, budget, languages):
        response = requests.post(
            f"{self.base_url}/campaigns/generate",
            headers={"X-API-Key": self.api_key},
            json={
                "city": city,
                "business_type": business_type,
                "festival": festival,
                "budget": budget,
                "languages": languages
            }
        )
        response.raise_for_status()
        return response.json()

# Usage
client = BharatMarketClient("YOUR_API_KEY")
campaign = client.generate_campaign(
    city="jaipur",
    business_type="jewelry",
    festival="dhanteras_2024",
    budget=25000,
    languages=["hindi", "english"]
)
```

### JavaScript/TypeScript

```typescript
class BharatMarketClient {
  constructor(private apiKey: string, private baseUrl = "https://api.bharatmarket.ai/v1") {}

  async generateCampaign(request: CampaignRequest): Promise<CampaignResponse> {
    const response = await fetch(`${this.baseUrl}/campaigns/generate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": this.apiKey,
      },
      body: JSON.stringify(request),
    });
    
    if (!response.ok) {
      throw new Error(`API error: ${response.status}`);
    }
    
    return response.json();
  }
}

// Usage
const client = new BharatMarketClient("YOUR_API_KEY");
const campaign = await client.generateCampaign({
  city: "jaipur",
  business_type: "jewelry",
  festival: "dhanteras_2024",
  budget: 25000,
  languages: ["hindi", "english"]
});
```

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for API version history and breaking changes.
