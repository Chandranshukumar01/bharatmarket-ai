# Deployment Guide

> **Current Architecture:** Edge-Native Serverless

This document outlines the deployment strategy for BharatMarket AI. The system
is designed to run on free-tier and cost-optimized infrastructure while delivering
elite performance via Vercel's Edge Network.

## Production Stack Reality

| Component | Provider | Role | Status |
|-----------|----------|------|--------|
| **Edge API / UI** | Vercel | Primary Serving Path | **Active** |
| **Backend API** | Render | Fallback / Admin | **Optional / Fallback** |
| **Database** | Supabase (PostgreSQL) | Business Data | **Active** |
| **Cache (L2)** | Upstash (Redis) | Backend Cache | **Optional** |

**Crucial Deployment Fact:** The system works perfectly fine for all core prediction
queries *even if the Render backend is completely OFF*. The Vercel deployment contains
the entire precomputed prediction dataset.

---

## 1. Deploying the Edge API & Frontend (Vercel)

This is the most critical part of the system. It hosts the Next.js UI and the
O(1) prediction edge routes.

1. Create a project in Vercel and link your GitHub repository.
2. Select the `frontend/next-app` directory as the Root Directory.
3. Use the default Next.js build settings.
4. Add the following Environment Variables:
   - `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`
   - `CLERK_SECRET_KEY`
   - `BACKEND_API_URL` (URL of your deployed Render service, e.g., `https://api.yourdomain.com/api/v1`)
5. Deploy.

**Verifying the Edge Cache:**
Make a POST request to `/api/predictions/festival` on your Vercel domain. Inspect the response headers:
- You should see `x-cache-layer: edge-hit` or `edge-miss`.
- You should see `x-vercel-cache: HIT` on subsequent requests to the same region.

---

## 2. Generating the Precomputed Dataset (Offline)

Before the Vercel Edge can serve predictions autonomously, you must generate the data shards.
This process is run locally or via CI/CD.

```bash
cd apps/backend
export PYTHONPATH=$PYTHONPATH:$(pwd)
export GOOGLE_API_KEY="your_api_key"

# Generate shards directly into the Next.js public directory
python ../../scripts/precompute_shards.py --out-dir ../../frontend/next-app/public/data/predictions --version v1
```

Once generated, commit the `public/data/predictions/*.json` files to Git, triggering a Vercel deployment.

---

## 3. Deploying the Fallback Backend (Render)

The backend is ONLY used for dynamic queries, user management mutations, or combinations
missing from the edge dataset.

1. Create a "Web Service" on Render.com.
2. Root Directory: `apps/backend`
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
5. Environment Variables:
   - `DATABASE_URL` (Supabase connection string)
   - `REDIS_URL` (Upstash connection string, optional)
   - `GOOGLE_API_KEY`
   - `CLERK_SECRET_KEY`
   - `CLERK_PUBLISHABLE_KEY`

**Keepalive Note:** Render free tier spins down after 15 minutes of inactivity. This is
acceptable, as the core prediction path on Vercel does not depend on the backend being awake.
If you need 100% backend uptime, use a cron job to ping the `/health/ready` endpoint.

---

## 4. Deploying the Database (Supabase)

1. Create a Supabase project.
2. Run the Alembic migrations against the database URL.

```bash
cd apps/backend
export DATABASE_URL="postgresql://postgres:[PASSWORD]@db.[PROJECT_ID].supabase.co:5432/postgres"
alembic upgrade head
```

---

## Troubleshooting

### Edge Route Returns `backend-fallback`
If the Vercel edge route constantly returns `x-cache-layer: backend-fallback`:
1. Check that the dataset was generated and committed to the correct directory (`frontend/next-app/public/data/predictions`).
2. Verify the dataset version string matches the code.
3. Ensure the input parameters (city, festival, business type) exactly match the normalized keys.

### Backend Refuses Connection
If the backend is rejecting connections, ensure CORS is correctly configured in `apps/backend/api/main.py` to allow your Vercel domain.
