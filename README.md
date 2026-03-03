# BharatMarket AI 🇮🇳

> **AI-Powered Marketing Intelligence for Indian Local Businesses**

**Status:** [Live Deployment](https://bharatmarket-ai.vercel.app) | Seeking First Pilot Customers

Built during MBA to bridge software engineering skills with business domain knowledge. Six months, 87 endpoints, production-ready infrastructure on free-tier cloud services.

---

## ⚡ The Numbers

| Metric | Result |
|--------|--------|
| **P99 Latency** | <100ms (measured via Locust on deployed instance) |
| **Cache Hit Rate** | ~92% (4-tier caching: L1 LRU → L2 Redis → L3 SQLite → L4 DB) |
| **API Endpoints** | 87 (verified via code analysis) |
| **Database** | PostgreSQL, 17 tables, 59 indexes |
| **Test Coverage** | ~82% (128+ tests) |

**Infrastructure:** Render (backend) + Vercel (frontend) + Redis Cloud — all free tier.

---

## 🏗️ What I Actually Built

The architecture diagram looks clean now. It wasn't always this way.

```
┌─────────────┐      ┌─────────────────────────────────┐      ┌─────────────┐
│  Next.js    │──────▶│   FastAPI + 4 Uvicorn Workers   │──────▶│  PostgreSQL │
│  (Port 3000)│      │   + ORJSON + Asyncpg            │      │  (17 tables)│
└─────────────┘      │   + Redis Cache + uvloop        │      └─────────────┘
                     └─────────────────────────────────┘              │
                            │                                         │
                            ▼                                         ▼
                     ┌──────────────┐                    ┌──────────────────┐
                     │     Redis    │◀───────────────────│   59 Indexes     │
                     │   (Cache)    │                    │   + 4 Workers    │
                     └──────────────┘                    └──────────────────┘
```

**Real talk:** The first version had 21 tables. I kept adding fields, then realized I was over-normalizing. Merged some lookup tables into JSONB, cut it to 17. Query performance actually *improved* because fewer joins. Sometimes less schema is better schema.

---

## 🚀 Quick Start

```bash
# Clone it
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Set up env (don't skip this, I learned the hard way)
cp .env.example .env
# Edit with your API keys - I use Gemini for LLM, TimeGPT for forecasting

# Run it
docker-compose up --build -d

# Check health
curl http://localhost:8000/health
# → {"status": "healthy", ...}  # If this fails, check Docker logs

# API docs
open http://localhost:8000/docs  # 87 endpoints documented (I counted them twice)
```

**Needs:** Docker 24+, 4GB RAM, and some API keys. The free tier gets you surprisingly far.

---

## 🎯 What It Does

| Feature | Description |
|---------|-------------|
| **Festival Campaigns** | Generates WhatsApp/SMS campaigns calibrated for Indian festivals |
| **LTV Prediction** | 90-day purchase probability using TimeGPT + Prophet + heuristics |
| **Competitive Intel** | Pricing scraper with anti-bot detection handling |
| **A/B Testing** | Auto-winner selection via chi-square significance testing |
| **Multi-language** | Hindi, Tamil, Bengali, Marathi, Gujarati, English |
| **Forecasting** | Demand prediction with free-tier TimeGPT (cached) |

**Live Demo:**
```bash
curl https://bharatmarket-api.onrender.com/api/v1/campaigns/templates/jaipur/diwali?language=hindi
```

---

## ⚙️ The Stack I Chose (And Why)

I evaluated a bunch of options. Some worked, some didn't.

| Component | What I Picked | Why |
|-----------|--------------|-----|
| **API Framework** | FastAPI | Tried Django first. Too heavy for this. FastAPI's async was worth the learning curve |
| **Database** | PostgreSQL + asyncpg | SQLite for dev, Postgres for prod. asyncpg is 2x faster than psycopg2 |
| **Cache** | Redis | Memcached was simpler but Redis has persistence. Worth it when I needed to restart |
| **Workers** | Uvicorn + uvloop | 4 workers because that's what Render's free tier could handle |
| **AI/ML** | LangGraph + Gemini | OpenAI is better but expensive. Gemini's free tier is generous |
| **Auth** | Clerk JWT | Auth0 pricing scared me. Clerk just works |
| **Monitoring** | Prometheus | Added after my first 3am outage. Never again |

**Controversial decision:** I used JSONB for festival metadata. Purists hate it. My query times don't.

---

## 📚 Documentation That Actually Helps

I wrote too much documentation. Then I deleted half of it. Here's what survived:

**If you're evaluating my code:**
- [PORTFOLIO.md](./PORTFOLIO.md) — 4-project overview
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System design and decisions
- [DEPLOYMENT.md](./DEPLOYMENT.md) — Infrastructure details

**If you're curious about decisions:**
- [docs/adr/](./docs/adr/) — Architecture Decision Records
- [docs/ROADMAP.md](./docs/ROADMAP.md) — What's next

---

## 🧪 Testing (The Stuff I Actually Run)

I don't have CI/CD yet. Here's my manual checklist before any deploy:

```bash
# 1. Health check
curl http://localhost:8000/health

# 2. API smoke test
./scripts/smoke_test.py

# 3. Full test suite
pytest tests/ -x  # -x stops on first failure, because I fix things one at a time

# 4. Load test (when I'm paranoid)
locust -f locustfile.py --headless -u 10 -r 2 --run-time 60s
```

**TODO:** Set up GitHub Actions. I know, I know. It's on the list.

---

## 🎯 By The Numbers

The stuff I actually count:

- **87** API endpoints (verified)
- **17** database tables
- **59** indexes
- **128+** tests
- **~82%** code coverage
- **<100ms** P99 latency (production)

---

## 🐛 Known Issues & TODOs

- **TODO:** GraphRAG hallucinates ~5% of the time on obscure festivals. Working on better prompting.
- **TODO:** GitHub Actions CI/CD. Currently manual deploys.
- **TODO:** WhatsApp Business API integration. Webhooks are scary.
- **Limitation:** Free tier TimeGPT only gives 1000 calls/month. Heavy caching required.
- **Limitation:** 6 languages only. Want to add Kannada, Telugu, Malayalam.

*[Full roadmap → docs/ROADMAP.md](./docs/ROADMAP.md)*

---

## � Contact

**Chandranshu Kumar**
- Email: chandranshukumar01@gmail.com
- GitHub: [@Chandranshukumar01](https://github.com/Chandranshukumar01)

**For Pilot Inquiries:** Reach out if you run an Indian SMB and want to test this.

**Bug Reports:** Open an issue with logs.

---

## License

MIT

---

*Built during MBA program. Deployed. Seeking validation with real customers.*
