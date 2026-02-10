# Render Environment Variables Setup

## Required Environment Variables for Render Deployment

Add these to your Render Dashboard → Environment Variables section.

---

## Core Application Settings

| Variable | Value | Description |
|----------|-------|-------------|
| `APP_NAME` | `BharatMarket AI` | Application display name |
| `ENVIRONMENT` | `production` | Deployment environment |
| `DEBUG` | `false` | Debug mode (disable in prod) |
| `TEST_MODE` | `false` | Test mode (disable in prod) |

---

## Database & Cache (Required)

| Variable | Source | Description |
|----------|--------|-------------|
| `DATABASE_URL` | PostgreSQL | PostgreSQL connection string from Render |
| `REDIS_URL` | Redis Cloud or Upstash | Redis cache connection string |

**PostgreSQL on Render:**
- Create PostgreSQL service on Render
- Copy the `Internal Connection String`
- Format: `postgresql://username:password@host:port/database`

**Redis Options:**
1. **Upstash Redis** (Free tier): Get URL from https://upstash.com
2. **Redis Cloud** (Free tier): Get URL from https://redis.com/try-free/

---

## API Keys (Required for Features)

### LLM & AI Services

| Variable | Source | Description |
|----------|--------|-------------|
| `GOOGLE_API_KEY` | Google AI Studio | Gemini API key for campaign generation |
| `GOOGLE_MODEL` | `gemini-2.0-flash` | Model name (migrate to gemini-2.5-flash-lite by Mar 2026) |
| `OPENAI_API_KEY` | OpenAI Platform | OpenAI API key (optional, backup) |

### Authentication

| Variable | Source | Description |
|----------|--------|-------------|
| `CLERK_SECRET_KEY` | Clerk Dashboard | Backend API key for auth validation |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk Dashboard | Frontend Clerk key |

### Email Notifications (Resend)

| Variable | Source | Description |
|----------|--------|-------------|
| `RESEND_API_KEY` | Resend Dashboard | API key for sending emails |
| `ENABLE_EMAIL_NOTIFICATIONS` | `true` | Enable email service |

**Setup Resend:**
1. Sign up at https://resend.com (free tier: 3000 emails/month)
2. Add and verify your domain
3. Generate API key
4. Add `RESEND_API_KEY` to Render

### Webhook Integrations

| Variable | Value | Description |
|----------|-------|-------------|
| `ENABLE_WEBHOOKS` | `true` | Enable webhook service |
| `WEBHOOK_SECRET` | Generate random string | HMAC signature secret |

**Generate Webhook Secret:**
```bash
openssl rand -hex 32
```

### PDF Export

| Variable | Value | Description |
|----------|-------|-------------|
| `ENABLE_PDF_EXPORT` | `true` | Enable PDF generation service |

---

## TimeGPT Forecasting (Optional)

| Variable | Source | Description |
|----------|--------|-------------|
| `TIMEGPT_API_KEY` | Nixtla Dashboard | For festival sales predictions |
| `ENABLE_TIMEGPT` | `true` | Enable TimeGPT predictions |

**Setup TimeGPT:**
1. Sign up at https://docs.nixtla.io/
2. Get API key from dashboard
3. Add to Render environment

---

## Neo4j GraphRAG (Optional - for production)

| Variable | Source | Description |
|----------|--------|-------------|
| `NEO4J_URI` | Neo4j Aura | Neo4j connection URI |
| `NEO4J_USER` | Neo4j Aura | Username (usually `neo4j`) |
| `NEO4J_PASSWORD` | Neo4j Aura | Password from Aura console |
| `ENABLE_NEO4J` | `true` | Enable Neo4j GraphRAG |

**Neo4j Aura Free Tier:**
1. Sign up at https://neo4j.com/cloud/aura/
2. Create free instance
3. Copy connection details
4. **Without Neo4j:** System runs in simulation mode

---

## Monitoring & Observability (Optional)

| Variable | Value | Description |
|----------|-------|-------------|
| `ENABLE_PROMETHEUS` | `true` | Enable metrics endpoint |
| `ENABLE_OBSERVABILITY` | `false` | OpenTelemetry tracing |

---

## Complete .env Template for Render

```bash
# Core
APP_NAME=BharatMarket AI
ENVIRONMENT=production
DEBUG=false
TEST_MODE=false

# Database (Fill from Render PostgreSQL)
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Redis (Fill from Upstash or Redis Cloud)
REDIS_URL=rediss://default:password@host:6379

# AI APIs (Required)
GOOGLE_API_KEY=your_google_ai_key_here
GOOGLE_MODEL=gemini-2.0-flash
OPENAI_API_KEY=your_openai_key_here  # Optional

# Auth (Required)
CLERK_SECRET_KEY=sk_test_your_secret_key
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_your_publishable_key

# Email Service
ENABLE_EMAIL_NOTIFICATIONS=true
RESEND_API_KEY=re_your_resend_api_key

# Webhook Service
ENABLE_WEBHOOKS=true
WEBHOOK_SECRET=your_generated_secret_here

# PDF Export
ENABLE_PDF_EXPORT=true

# TimeGPT (Optional)
ENABLE_TIMEGPT=true
TIMEGPT_API_KEY=your_timegpt_key_here

# Neo4j (Optional - system works without it)
ENABLE_NEO4J=false
NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_neo4j_password

# Monitoring
ENABLE_PROMETHEUS=true
ENABLE_OBSERVABILITY=false
```

---

## Deployment Checklist

- [ ] Add `DATABASE_URL` from Render PostgreSQL
- [ ] Add `REDIS_URL` from Upstash/Redis Cloud
- [ ] Add `GOOGLE_API_KEY` for Gemini
- [ ] Add `CLERK_SECRET_KEY` and publishable key
- [ ] Add `RESEND_API_KEY` for emails
- [ ] Generate and add `WEBHOOK_SECRET`
- [ ] Set all `ENABLE_*` flags to `true`
- [ ] Optional: Add `TIMEGPT_API_KEY`
- [ ] Optional: Add `NEO4J_*` for GraphRAG
- [ ] Deploy to Render

---

## Post-Deployment Verification

Test the services after deployment:

```bash
# Test Email Service Status
curl https://your-app.onrender.com/api/v1/emails/status

# Test Webhook Service Status  
curl https://your-app.onrender.com/api/v1/webhooks/status

# Test PDF Service Status
curl https://your-app.onrender.com/api/v1/pdf/status

# Test Campaign Generation
curl -X POST https://your-app.onrender.com/api/v1/campaigns/generate \
  -H "Content-Type: application/json" \
  -d '{"city":"jaipur","festival":"diwali","business_type":"jewelry","language":"hi"}'
```

---

## Free Tier Limits (Important)

| Service | Free Tier Limit | Action if Exceeded |
|---------|-----------------|-------------------|
| Render Web Service | 750 hours/month | Auto-sleeps after 15 min idle |
| Render PostgreSQL | 1GB storage | Monitor usage |
| Upstash Redis | 10K commands/day | Implement caching strategy |
| Resend | 3000 emails/month | Monitor dashboard |
| Clerk | 5000 MAU | Monitor users |
| Neo4j Aura | 200K queries/day | Simulation mode fallback |

**Keepalive Strategy:**
- Ping every 3-5 days to keep Supabase active
- Render auto-sleeps but wakes on first request (~30s cold start)

---

## Migration Timeline (2026)

1. **By March 31, 2026:** Update `GOOGLE_MODEL` to `gemini-2.5-flash-lite`
2. **Ongoing:** Keep Supabase alive with regular pings
3. **Monitor:** Render hours usage (750/month limit)

---

*Document Version: 1.0*
*Last Updated: February 10, 2026*
