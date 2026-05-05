# Quick Start Guide

> **Version:** 2.0.0 (Edge-Native Architecture)
> **Last Updated:** May 2026

Get the BharatMarket AI Edge Prediction API running locally in 5 minutes.

---

## 1. Prerequisites

- **Node.js 18+** (for Next.js Edge UI)
- **Python 3.12** (for offline data precomputation)

---

## 2. Clone and Install

```bash
# Clone the repository
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Install frontend dependencies
cd frontend/next-app
npm install
```

---

## 3. Generate the Prediction Shards

The Edge API requires precomputed static JSON shards to function. We generate these offline.

```bash
# Open a new terminal from the repository root
cd apps/backend

# Create a virtual environment and install dependencies
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Mac/Linux

pip install -r requirements.txt

# Run the precompute script to generate 65 city shards
export PYTHONPATH=$PYTHONPATH:$(pwd)
python ../../scripts/precompute_shards.py --out-dir ../../frontend/next-app/public/data/predictions --version v1
```

*You should now see `*.json` files inside `frontend/next-app/public/data/predictions/`.*

---

## 4. Start the Edge Server

```bash
# Return to the frontend directory
cd frontend/next-app

# Start the Next.js development server
npm run dev
```

The server is now running at `http://localhost:3000`.

---

## 5. Make a Prediction Request

Test the Edge API with an O(1) shard lookup. Notice the sub-20ms response time.

**Using cURL:**

```bash
curl -X POST http://localhost:3000/api/predictions/festival \
  -H "Content-Type: application/json" \
  -d '{
    "city": "mumbai",
    "festival": "diwali",
    "business_type": "jewelry",
    "historical_avg_daily_sales": 75000
  }'
```

**Expected Response:**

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

Check the HTTP headers of the response. You will see `x-cache-layer: edge-hit` confirming that no backend compute was used.

---

## 6. (Optional) Start the Fallback Backend

If you intend to test dynamic/unknown queries that aren't in the precomputed dataset, you can spin up the Render fallback backend.

```bash
cd apps/backend
venv\Scripts\activate
uvicorn api.main:app --port 8000
```

*Note: You must set `BACKEND_API_URL=http://localhost:8000/api/v1` in your `frontend/next-app/.env.local` file for the edge route to forward unknown queries.*
