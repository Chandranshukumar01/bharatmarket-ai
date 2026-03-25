# Deployment Guide

Deploy BharatMarket AI to production on Render and Vercel.

---

## Deployment Overview

| Component | Platform | Plan | URL |
|-----------|----------|------|-----|
| Backend API | Render | Free | `https://bharatmarket-api.onrender.com` |
| Frontend | Vercel | Free | `https://bharatmarket-ai.vercel.app` |
| Database | Render | Free | Managed PostgreSQL |
| Cache | Render | Free | Managed Redis |
| Monitoring | GlitchTip | Self-hosted | `https://glitchtip.yourdomain.com` |

---

## Prerequisites

Before deploying:

1. **GitHub repository** with code pushed to `main` branch
2. **Render account** (signup at render.com)
3. **Vercel account** (signup at vercel.com)
4. **Required API keys**:
   - Google API Key (for Gemini AI)
   - Clerk account (for authentication)

---

## Backend Deployment (Render)

### Step 1: Create PostgreSQL Database

1. Go to Render Dashboard → New → PostgreSQL
2. Name: `bharatmarket-postgres`
3. Plan: Free
4. Region: Singapore (closest to target users)
5. Create database
6. Copy the **Internal Database URL** for later

### Step 2: Create Redis Instance

1. Render Dashboard → New → Redis
2. Name: `bharatmarket-redis`
3. Plan: Free
4. Region: Singapore
5. Copy the **Internal Redis URL** for later

### Step 3: Deploy FastAPI Service

1. Render Dashboard → New → Web Service
2. Connect your GitHub repository
3. Configure:

```yaml
Name: bharatmarket-api
Runtime: Python
Build Command: pip install -r requirements/prod.txt
Start Command: uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT --workers 1 --loop uvloop
Plan: Free
Region: Singapore
```

4. Add environment variables:

```bash
# Required
PYTHON_VERSION=3.12.10
DATABASE_URL=<from step 1>
REDIS_URL=<from step 2>
GOOGLE_API_KEY=your_google_api_key
CLERK_SECRET_KEY=sk_test_or_sk_live_your_key
CLERK_PUBLISHABLE_KEY=pk_test_or_pk_live_your_key

# Optional but recommended
GLITCHTIP_DSN=https://key@glitchtip.com/project_id
CORS_ORIGINS=["https://bharatmarket-ai.vercel.app", "http://localhost:3000"]
ENABLE_TIMEGPT=true
ENABLE_VECTOR_SEARCH=true
NEO4J_URI=bolt://your-neo4j-instance:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

5. Click **Create Web Service**

### Step 4: Verify Deployment

```bash
# Check health endpoint
curl https://bharatmarket-api.onrender.com/health/ready

# Expected response
{"status": "healthy", "version": "1.0.0"}
```

---

## Frontend Deployment (Vercel)

### Step 1: Import Project

1. Go to [vercel.com](https://vercel.com) → Add New Project
2. Import your GitHub repository
3. Configure:

```yaml
Framework Preset: Next.js
Root Directory: frontend/next-app
Build Command: npm run build
Output Directory: .next
```

### Step 2: Environment Variables

Add these in Vercel Dashboard → Project Settings → Environment Variables:

```bash
NEXT_PUBLIC_API_URL=https://bharatmarket-api.onrender.com/api/v1
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_or_pk_live_your_key
```

### Step 3: Deploy

Click **Deploy**. Vercel will:
1. Install dependencies (`npm ci`)
2. Build the application
3. Deploy to global CDN

### Step 4: Configure rewrites

Create `vercel.json` in `frontend/next-app/`:

```json
{
  "rewrites": [
    {
      "source": "/api/(.*)",
      "destination": "https://bharatmarket-api.onrender.com/api/$1"
    }
  ]
}
```

Push to GitHub and redeploy.

---

## Docker Deployment (Alternative)

For self-hosted or other platforms:

```bash
# Build image
docker build -t bharatmarket-api .

# Run container
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql://... \
  -e REDIS_URL=redis://... \
  -e GOOGLE_API_KEY=... \
  bharatmarket-api
```

### docker-compose.yml

```yaml
version: '3.8'
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:pass@postgres:5432/bharatmarket
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - postgres
      - redis

  postgres:
    image: postgres:15
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass
      - POSTGRES_DB=bharatmarket
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

---

## Environment Variables Reference

### Required

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:pass@host:5432/db` |
| `REDIS_URL` | Redis connection string | `redis://host:6379/0` |
| `GOOGLE_API_KEY` | Google Gemini API key | `AIza...` |
| `CLERK_SECRET_KEY` | Clerk backend key | `sk_test_...` |
| `CLERK_PUBLISHABLE_KEY` | Clerk frontend key | `pk_test_...` |

### Optional

| Variable | Description | Default |
|----------|-------------|---------|
| `GLITCHTIP_DSN` | Error tracking DSN | - |
| `CORS_ORIGINS` | Allowed origins | `["*"]` |
| `ENABLE_TIMEGPT` | Enable forecasting | `false` |
| `ENABLE_VECTOR_SEARCH` | Enable semantic search | `false` |
| `NEO4J_URI` | Neo4j connection | - |
| `LOG_LEVEL` | Logging level | `INFO` |

---

## Health Checks

### Automatic (Render)

Render checks `/health/ready` every few seconds. If it fails 3 times, the service restarts.

### Manual Check

```bash
# Liveness (K8s/Docker)
curl https://your-api.com/health/live

# Readiness (full system check)
curl https://your-api.com/health/ready
```

### Expected Response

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

## Monitoring & Alerting

### GlitchTip Setup (Error Tracking)

1. Deploy GlitchTip (self-hosted) or use Sentry
2. Add DSN to environment variables:
   ```bash
   GLITCHTIP_DSN=https://key@glitchtip.com/project_id
   ```
3. Errors will be automatically captured

### Log Aggregation

View logs in:
- **Render Dashboard**: Service → Logs
- **Vercel Dashboard**: Project → Functions

### Custom Monitoring

```bash
# Check rate limiting status
curl https://api.bharatmarket.ai/v1/admin/rate-limits

# View metrics (if Prometheus enabled)
curl https://api.bharatmarket.ai/metrics
```

---

## Backup & Recovery

### Database Backups

**Render (Automatic)**:
- Free tier: Daily backups, 7-day retention
- Paid tiers: Point-in-time recovery

**Manual Backup**:
```bash
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d).sql
```

**Restore**:
```bash
psql $DATABASE_URL < backup_20240315.sql
```

### Redis Data

- Enable AOF persistence in Redis settings
- For critical data, backup RDB files

---

## Scaling

### Vertical Scaling (Render)

1. Dashboard → Service → Settings
2. Change plan: Free → Starter → Standard
3. More RAM/CPU = more concurrent requests

### Horizontal Scaling (Future)

When you outgrow single instance:

```yaml
# render.yaml for multiple instances
services:
  - type: web
    name: bharatmarket-api-1
    ...
  - type: web
    name: bharatmarket-api-2
    ...
```

Use a load balancer in front.

---

## Security Checklist

Before going live:

- [ ] `CLERK_SECRET_KEY` is production key (sk_live_)
- [ ] `GOOGLE_API_KEY` has rate limits configured
- [ ] Database has strong password
- [ ] CORS origins restricted to known domains
- [ ] Environment variables not in code
- [ ] `.env` file in `.gitignore`
- [ ] SSL/TLS enabled (Render/Vercel default)
- [ ] API key authentication enabled
- [ ] Rate limiting configured

---

## Troubleshooting Deployment

### Service won't start

```bash
# Check logs in Render Dashboard
# Common issues:
# 1. Missing env vars
# 2. Database connection failed
# 3. Port not set to $PORT
```

### Database connection errors

```bash
# Verify DATABASE_URL format
postgresql://username:password@hostname:port/database

# Test connection locally
psql $DATABASE_URL -c "SELECT 1"
```

### Frontend can't reach API

1. Check `NEXT_PUBLIC_API_URL` is set correctly
2. Verify CORS origins include frontend domain
3. Check network tab for preflight errors

---

## Updating Production

### Automated (GitHub Integration)

1. Push to `main` branch
2. Render auto-deploys (takes 2-3 minutes)
3. Vercel auto-deploys (takes 1-2 minutes)

### Manual Deploy

```bash
# Trigger Render deploy
curl -X POST $RENDER_DEPLOY_HOOK

# Or use Render CLI
render deploy
```

### Zero-Downtime Deploys

Render uses rolling deploys by default:
1. New instance starts
2. Health check passes
3. Traffic switches to new instance
4. Old instance shuts down

---

## Cost Estimation

### Free Tier (Current)

| Service | Monthly Cost |
|---------|--------------|
| Render Web Service | $0 |
| Render PostgreSQL | $0 |
| Render Redis | $0 |
| Vercel | $0 |
| **Total** | **$0** |

Limitations:
- Render: Sleeps after 15 min inactivity (30-60s cold start)
- Vercel: 100GB bandwidth limit
- Database: 1GB storage limit

### Production Scaling

| Service | Starter Plan | Est. Monthly |
|---------|--------------|--------------|
| Render Web | Starter ($7) | $7 |
| Render PostgreSQL | Starter ($7) | $7 |
| Render Redis | Starter ($7) | $7 |
| Vercel Pro | Pro ($20) | $20 |
| **Total** | | **~$41** |

---

## Support & Resources

- [Render Docs](https://render.com/docs)
- [Vercel Docs](https://vercel.com/docs)
- [FastAPI Deployment](https://fastapi.tiangolo.com/deployment/)
- [Troubleshooting Guide](TROUBLESHOOTING.md)
