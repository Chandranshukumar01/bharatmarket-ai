# Deployment

> **Live**: [bharatmarket-ai.vercel.app](https://bharatmarket-ai.vercel.app)  
> **API**: [bharatmarket-api.onrender.com](https://bharatmarket-api.onrender.com)  
> **Status**: Deployed on free-tier infrastructure

---

Current deployment uses Render (backend) + Vercel (frontend) + Redis Cloud — all free tier.

Health check: `curl https://bharatmarket-api.onrender.com/health`

---

## Table of Contents

1. [Quick Deploy (Render)](#quick-deploy-render)
2. [Environment Variables](#environment-variables)
3. [Docker Deployment](#docker-deployment)
4. [Production Checklist](#production-checklist)
5. [Troubleshooting](#troubleshooting)

---

## 🚀 Quick Deploy (Render - Recommended)

### Prerequisites
- [Render account](https://render.com) (free tier works)
- [GitHub account](https://github.com) with repo pushed

### Step 1: Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit: BharatMarket AI v1.0"
git branch -M main
git remote add origin https://github.com/Chandranshukumar01/bharatmarket-ai.git
git push -u origin main
```

### Step 2: Deploy Backend (Web Service)
1. Go to [Render Dashboard](https://dashboard.render.com)
2. Click **New +** → **Web Service**
3. Connect your GitHub repo `bharatmarket-ai` 
4. Configure:
   ```
   Name: bharatmarket-api
   Environment: Docker
   Docker Build Context: .
   Dockerfile Path: ./Dockerfile
   Port: 8000
   ```
5. **Environment Variables:**
   ```bash
   DATABASE_URL=postgresql://user:pass@hostname:5432/bharatmarket
   REDIS_URL=redis://hostname:6379
   OPENAI_API_KEY=sk-... (optional, for real AI)
   WEB_CONCURRENCY=4
   UVICORN_WORKERS=4
   UVICORN_THREADS=2
   ```
6. Click **Create Web Service**

**Build time:** ~3 minutes  
**Live URL:** `https://bharatmarket-api.onrender.com` 

### Step 3: Deploy PostgreSQL
1. Render Dashboard → **New +** → **PostgreSQL**
2. Name: `bharatmarket-db` 
3. Plan: Free (or Starter $7/month for persistence)
4. Copy **Internal Database URL** to backend env vars

### Step 4: Deploy Redis
1. Render Dashboard → **New +** → **Redis**
2. Name: `bharatmarket-cache` 
3. Plan: Free
4. Copy **Internal Redis URL** to backend env vars

### Step 5: Verify Deployment
```bash
curl https://bharatmarket-api.onrender.com/health
# → {"status": "healthy", "dependencies": {"postgres": "ok", "redis": "ok"}}
```

---

## 🐳 Docker Deployment (Any Platform)

### Local Production (Docker Compose)
```bash
# Clone
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Configure
cp .env.example .env
# Edit .env with production values

# Deploy
docker-compose -f docker-compose.yml up --build -d

# Verify
docker-compose ps
curl http://localhost:8000/health
```

### Production Optimizations Applied
| Optimization | Implementation | Impact |
|--------------|----------------|--------|
| **4 Uvicorn Workers** | `UVICORN_WORKERS=4` | 4x throughput |
| **uvloop + httptools** | `--loop uvloop --http httptools` | 2x faster async |
| **ORJSON** | `ORJSONResponse` | 10x JSON speed |
| **No Access Logs** | `--no-access-log` | Reduced I/O |
| **Connection Pooling** | SQLAlchemy `pool_size=20` | Efficient DB usage |

---

## ⚙️ Environment Variables

### Required
| Variable | Example | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `postgresql://user:pass@host:5432/db` | PostgreSQL connection |
| `REDIS_URL` | `redis://host:6379` | Redis cache connection |

### Optional (AI Features)
| Variable | Example | Purpose |
|----------|---------|---------|
| `OPENAI_API_KEY` | `sk-...` | GPT-4 for campaign generation |
| `ANTHROPIC_API_KEY` | `sk-ant-...` | Claude alternative |
| `GEMINI_API_KEY` | `AIza...` | Google Gemini |

### Performance Tuning
| Variable | Default | Description |
|----------|---------|-------------|
| `WEB_CONCURRENCY` | `4` | Uvicorn worker processes |
| `UVICORN_THREADS` | `2` | Threads per worker |
| `UVICORN_LOOP` | `uvloop` | Fast event loop (uvloop/asyncio) |
| `UVICORN_HTTP` | `httptools` | Fast HTTP parser |

---

## Docker Deployment

### Local Production Build

```bash
# 1. Build
docker-compose -f docker-compose.yml up --build -d

# 2. Verify health
curl http://localhost:8000/health

# 3. Run tests
docker-compose exec backend python -m pytest
```

### Custom Registry

```bash
# Build for production registry
docker build -t registry.example.com/bharatmarket-ai:latest .
docker push registry.example.com/bharatmarket-ai:latest

# Deploy
docker pull registry.example.com/bharatmarket-ai:latest
docker run -p 8000:8000 \
  -e DATABASE_URL=... \
  -e REDIS_URL=... \
  registry.example.com/bharatmarket-ai:latest
```

---

## 🔒 Security Checklist

Before going live:
- [ ] `DEBUG=False` (no stack traces to users)
- [ ] `ALLOWED_HOSTS` set to your domain
- [ ] `SECRET_KEY` changed from default (32+ random chars)
- [ ] Database using SSL (`sslmode=require`)
- [ ] Redis password protected (if exposed)
- [ ] CORS origins restricted (not `*`)
- [ ] Non-root container (already configured: `appuser`)

---

## 📊 Monitoring & Logs

### Health Checks
```bash
# Application health
curl https://your-api.com/health

# Database connectivity
curl https://your-api.com/health | jq '.dependencies.postgres'

# Redis connectivity  
curl https://your-api.com/health | jq '.dependencies.redis'
```

### Render Logs
Dashboard → Web Service → **Logs** tab

### Docker Logs
```bash
docker-compose logs -f backend
docker-compose logs -f postgres
```

---

## 🔄 CI/CD (GitHub Actions)

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy to Render
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to Render
        run: |
          curl -X POST ${{ secrets.RENDER_DEPLOY_HOOK }}
```

**Setup:**
1. Render → Web Service → **Settings** → **Deploy Hook**
2. Copy URL to GitHub Secrets as `RENDER_DEPLOY_HOOK` 

---

## 🆘 Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| `502 Bad Gateway` | Workers crashed | Check logs: `docker-compose logs backend` |
| `Connection refused` | DB not ready | Add `depends_on` + healthcheck in compose |
| High memory usage | Memory leak | Restart: `docker-compose restart backend` |
| Slow responses | No Redis | Verify `REDIS_URL` env var |
| CORS errors | Wrong origin | Update `ALLOWED_ORIGINS` in config |

---

## 💰 Cost Estimation (Render)

| Component | Free Tier | Starter ($7/mo) | Pro ($25/mo) |
|-----------|-----------|-----------------|--------------|
| **Web Service** | 512MB RAM, sleeps after 15min | 1GB RAM, always on | 2GB RAM, high availability |
| **PostgreSQL** | 1GB storage, 90-day expiry | 10GB, persistent | 100GB, backups |
| **Redis** | 25MB, no persistence | 100MB, persistence | 1GB, HA |
| **Total** | **$0** (dev/staging) | **$21/mo** (production) | **$75/mo** (scale) |

**Recommendation:** Free tier for portfolio/demo. Starter for production SMB usage.

---

## 🎯 Next Steps

1. **Deploy:** Follow Step 1-5 above
2. **Verify:** Health checks pass
3. **Load Test:** `hey -n 1000 -c 50 https://your-api.com/health`
4. **Monitor:** Watch Render dashboard for 24h
5. **Scale:** Upgrade to Starter when ready

---

**Questions?** [Open an issue](https://github.com/Chandranshukumar01/bharatmarket-ai/issues) or email: chandranshukumar01@gmail.com

---

**Last Updated:** March 30, 2026
**Verified On:** Render (Free + Standard tiers)
