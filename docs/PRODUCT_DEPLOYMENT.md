# Product Deployment

> **Domain-focused**: Feature deployment, configuration, environment setup, business logic  
> **Audience**: Product managers, new developers, business stakeholders setting up the platform  
> **Complement**: [Systems Deployment](../SYSTEMS_DEPLOYMENT.md) for infrastructure, optimization, and production operations

---

## Purpose
Complete guide for setting up and deploying BharatMarket AI from local development to production.

---

## 🌐 Live Production URLs

- **Frontend**: [https://bharatmarket-ai.vercel.app](https://bharatmarket-ai.vercel.app)
- **Backend API**: [https://bharatmarket-api.onrender.com/api/v1](https://bharatmarket-api.onrender.com/api/v1)
- **API Docs**: [https://bharatmarket-api.onrender.com/docs](https://bharatmarket-api.onrender.com/docs)
- **Health Monitoring**: [https://bharatmarket-api.onrender.com/health](https://bharatmarket-api.onrender.com/health)

---

## � Cost Breakdown

| Service | Free Tier Limits | Paid Tier (when needed) | Current Usage |
|---------|------------------|-------------------------|---------------|
| **Vercel (Frontend)** | 100GB bandwidth/month | $20/month Pro | ~5GB/month |
| **Render (Backend)** | 750 hours/month | $7/month Starter | ~200 hours/month |
| **Supabase (Database)** | 500MB storage, 2GB bandwidth | $25/month Pro | ~50MB storage |
| **Clerk (Auth)** | 5,000 MAU/month | $25/month Pro | ~100 MAU |
| **Gemini API** | 15 requests/minute | Pay-as-you-go | ~10 requests/day |
| **TOTAL** | **$0/month** | **~$77/month** | **$0/month** |

### Scaling Strategy
- **1-100 users**: Stay on free tiers ($0/month)
- **100-1000 users**: Upgrade to paid tiers (~$77/month)
- **1000+ users**: Consider self-hosting for cost optimization

---

## �🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Supabase account (free tier)
- Clerk account (free tier)

### Local Development Setup

```bash
# Clone and setup
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Backend setup
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt

# Frontend setup
cd frontend/next-app
npm install
cd ../..

# Configure environment
copy .env.example .env
copy frontend/next-app/.env.local.example frontend/next-app/.env.local
```

### Docker Setup (Recommended)

```bash
# Start all services
docker-compose up -d

# Start with monitoring extras
docker-compose --profile extras up -d

# Check services
docker-compose ps
```

Access points:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Neo4j: http://localhost:7474
- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090

---

## 🗄️ Database Setup (Supabase)

### 1. Create Supabase Project
1. Go to [database.new](https://database.new)
2. Name: `bharatmarket-ai`
3. Generate strong password
4. Choose closest region (e.g., Mumbai)

### 2. Initialize Database Tables
Run in Supabase SQL Editor:

```sql
-- Enable pgvector extension
create extension if not exists vector;

-- Campaign runs table
create table if not exists campaign_runs (
    id bigint primary key generated always as identity,
    created_at timestamptz default now() not null,
    city varchar(64) not null,
    festival varchar(128) not null,
    business_type varchar(64) not null,
    budget float8 not null,
    language varchar(32) not null,
    message text not null,
    cultural_score float8 not null,
    expected_roi float8 not null,
    draft_json jsonb,
    validation_json jsonb,
    raw_json jsonb
);

-- Prediction runs table
create table if not exists prediction_runs (
    id bigint primary key generated always as identity,
    created_at timestamptz default now() not null,
    city varchar(64) not null,
    festival varchar(128) not null,
    business_type varchar(64) not null,
    historical_avg_daily_sales float8 not null,
    expected_uplift_percent float8 not null,
    confidence float8 not null,
    model_used varchar(64) not null,
    raw_json jsonb
);

-- LangGraph checkpoints table
create table if not exists checkpoints (
    thread_id text not null,
    thread_ts text not null,
    parent_ts text,
    checkpoint bytea,
    metadata bytea,
    primary key (thread_id, thread_ts)
);

-- Performance indexes
create index if not exists idx_campaign_runs_city on campaign_runs(city);
create index if not exists idx_prediction_runs_city on prediction_runs(city);
```

### 3. Configure Row-Level Security (RLS)

```sql
-- Enable RLS
alter table campaign_runs enable row level security;
alter table prediction_runs enable row level security;

-- Public read policies (for portfolio viewing)
create policy "Public Read" on campaign_runs for select to anon using (true);
create policy "Public Read Predictions" on prediction_runs for select to anon using (true);

-- Authenticated write policies
create policy "Authenticated Write" on campaign_runs for insert to authenticated with check (true);
create policy "Authenticated Write Predictions" on prediction_runs for insert to authenticated with check (true);
```

### 4. Get Connection Details
1. Go to Project Settings → Database
2. Copy Connection URI (Transaction pooler mode, port 6543)
3. Format: `postgresql://postgres.xxxx:[PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres`

---

## ⚙️ Environment Configuration

### Backend (.env)

```bash
# Core Configuration
APP_NAME=BharatMarket AI
DEBUG=false

# Database (Supabase)
DATABASE_URL=postgresql://postgres.xxxx:[PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres

# Authentication (Clerk)
CLERK_SECRET_KEY=sk_test_...
CLERK_FRONTEND_API=sweet-aardvark-1.clerk.accounts.dev

# API Keys (Optional)
GOOGLE_API_KEY=your_google_api_key
GOOGLE_MODEL=gemini-1.5-flash
TIMEGPT_API_KEY=your_timegpt_key

# Optional Services
REDIS_URL=redis://localhost:6379/0
API_KEY=your_api_key
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW=60

# CORS Origins (Production)
CORS_ORIGINS=["https://bharatmarket-ai.vercel.app", "http://localhost:3000"]
```

### Frontend (frontend/next-app/.env.local)

```bash
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1  # or production URL
```

---

## 🌍 Production Deployment

### Vercel (Frontend)

1. **Connect GitHub Repository**
   - Sign up at [vercel.com](https://vercel.com)
   - Import GitHub repository
   - Framework preset: Next.js

2. **Configure Environment Variables**
   ```
   NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
   CLERK_SECRET_KEY=sk_test_...
   NEXT_PUBLIC_API_URL=https://bharatmarket-api.onrender.com/api/v1
   ```

3. **Deploy**
   - Automatic deployment on push to main branch
   - Custom domain (optional)

### Render (Backend)

1. **Create Web Service**
   - Sign up at [render.com](https://render.com)
   - Connect GitHub repository
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT`

2. **Configure Environment Variables**
   ```
   CORS_ORIGINS=["https://bharatmarket-ai.vercel.app", "http://localhost:3000"]
   CLERK_FRONTEND_API=sweet-aardvark-1.clerk.accounts.dev
   GOOGLE_MODEL=gemini-1.5-flash
   DATABASE_URL=your_supabase_url
   CLERK_SECRET_KEY=your_clerk_secret
   ```

3. **Deploy**
   - Automatic deployment on push
   - Health check available at `/health`

---

## 🔧 Configuration Reference

### Essential Variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `DATABASE_URL` | Yes | sqlite://./data/bharatmarket.db | Postgres connection |
| `CLERK_SECRET_KEY` | Yes | (empty) | JWT verification |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Yes | (empty) | Frontend auth |
| `GOOGLE_API_KEY` | No | (empty) | Gemini LLM access |
| `REDIS_URL` | No | redis://localhost:6379/0 | Analytics cache |

### Optional Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `API_KEY` | (empty) | Protect API routes |
| `RATE_LIMIT_REQUESTS` | 100 | Rate limit per window |
| `RATE_LIMIT_WINDOW` | 60 | Rate limit window (seconds) |
| `MAX_REQUEST_BODY_BYTES` | 1048576 | Max request size (1MB) |
| `LANGGRAPH_CHECKPOINTER` | memory | Workflow persistence |
| `ENABLE_OBSERVABILITY` | true | Langfuse integration |

---

## 🚨 Common Deployment Issues

### CORS Errors
**Symptoms**: Browser shows CORS blocked
**Fix**: Ensure `CORS_ORIGINS` includes your frontend domain

### Database Connection Failed
**Symptoms**: `/health` shows postgres error
**Fix**: Verify `DATABASE_URL` format and Supabase project status

### Clerk Authentication Failed
**Symptoms**: 401 Unauthorized errors
**Fix**: Verify Clerk keys are correctly set in both frontend and backend

### Cold Start Issues
**Symptoms**: Slow first request on Render
**Fix**: Add warm-up requests or consider Render's paid tier

---

## 📊 Health Monitoring

### Health Check Endpoint
```bash
curl https://bharatmarket-api.onrender.com/health
```

Expected response:
```json
{
  "status": "healthy",
  "dependencies": {
    "postgres": "ok",
    "redis": "not_configured",
    "neo4j": "not_configured"
  },
  "models": "loaded"
}
```

### Metrics Endpoint
```bash
curl https://bharatmarket-api.onrender.com/metrics
```

---

## 🔄 CI/CD Integration

### GitHub Actions (Optional)
```yaml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    - name: Install dependencies
      run: pip install -r requirements.txt
    - name: Run tests
      run: pytest -q
```

---

## 📞 Support

For deployment issues:
1. Check [TROUBLESHOOTING.md](CONTRIBUTING.md#troubleshooting)
2. Review platform logs (Render/Vercel dashboards)
3. Verify environment variables
4. Test with fresh clone

---

**Deployment Status**: ✅ Production Ready  
**Last Updated**: February 10, 2026
