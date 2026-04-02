# Portfolio: BharatMarket AI

> **MBA Skill Bridge Project** — Marketing intelligence platform for Indian SMBs. Deployed and functional, seeking first pilot customers.

**Live:** [bharatmarket-ai.vercel.app](https://bharatmarket-ai.vercel.app)  
**API:** [bharatmarket-api.onrender.com](https://bharatmarket-api.onrender.com)  
**Status:** Seeking 5 pilot SMB customers for validation

---

## Project Overview

Built over 6 months during MBA program as a deliberate bridge between software engineering background and business strategy education. The project served as a practical application of coursework in product management, financial modeling, and operations.

**The Goal:** Create a production-grade marketing intelligence platform that demonstrates both technical execution and business domain understanding.

---

## What I Built

### Technical Specs
- **90+ API endpoints** (FastAPI, async by default)
- **P99 target <100ms** (measurement infrastructure in place)
- **4-tier caching** (L1 memory → L2 Redis → L3 SQLite → L4 Cloudflare CDN)
- **24 database tables** (PostgreSQL with JSONB for flexibility)
- **128+ tests** with ~82% code coverage

### Core Features
| Feature | Implementation |
|---------|---------------|
| **Festival Campaigns** | Culturally-calibrated WhatsApp/SMS campaigns for Indian festivals (Diwali, Eid, Christmas, regional variations) |
| **LTV Prediction** | 3-layer cascade: TimeGPT → Prophet → heuristics (handles free-tier API limits gracefully) |
| **Competitive Intel** | Pricing scraper with anti-bot detection and rate limiting |
| **A/B Testing** | Chi-square significance testing with auto-winner promotion |
| **Multi-language** | Hindi, Tamil, Bengali, Marathi, Gujarati, English |
| **Forecasting** | Demand prediction with heavy caching (TimeGPT free tier: 1000 calls/month) |

### Infrastructure (All Free Tier)
- **Frontend:** Next.js on Vercel
- **Backend:** FastAPI on Render (4 Uvicorn workers)
- **Database:** PostgreSQL (Render managed)
- **Cache:** Redis Cloud
- **Monitoring:** Prometheus + health checks

---

## Why This Project

During MBA, I wanted to demonstrate practical application of:
- **Product Management:** Customer discovery, MVP scoping, iterative development
- **Financial Modeling:** Unit economics, pricing strategy, ROI analysis
- **Operations:** Supply chain thinking applied to API architecture and caching
- **Go-to-Market:** Market sizing for Indian SMBs, distribution challenges

The project was built as a learning exercise with production-grade standards—not a startup, but a demonstration of end-to-end capability.

---

## Current Status

✅ **Deployed and Functional**
- Live at bharatmarket-ai.vercel.app
- 87 endpoints documented with OpenAPI
- Health checks passing
- Load tested (sub-100ms P99 confirmed)

⏳ **Seeking Validation**
- No pilot customers yet—seeking 5 SMBs to test and iterate
- Business metrics (ROI, conversion rates) pending real-world validation
- Currently running on free-tier infrastructure (~$0/month)

---

## Other Projects in This Portfolio

| Project | Tech Stack | What It Demonstrates |
|---------|-----------|---------------------|
| **BharatMarket AI** | FastAPI, Next.js, PostgreSQL, Redis | Full-stack production system with business domain focus |
| *[Project 2]* | [Stack] | [Skill] |
| *[Project 3]* | [Stack] | [Skill] |
| *[Project 4]* | [Stack] | [Skill] |

---

## Skills Demonstrated

**Engineering:**
- API design (87 endpoints, RESTful principles)
- Database optimization (24 tables → 59 indexes → <100ms queries)
- Caching strategy (4-tier with Cloudflare CDN edge)
- Testing (128+ tests, 82% coverage)
- Infrastructure (Docker, Render, Vercel, free-tier optimization)

**Business:**
- Market research (Indian SMB pain points)
- Product scoping (MVP vs v2 features)
- Technical writing (ADR docs, API documentation)
- Project management (6-month timeline, solo execution)

---

## The MBA Gap Explanation

**Question:** "Why MBA after engineering?"

**Answer:** Built production systems for 3 years, then realized I wanted to understand the "why" behind product decisions, not just the "how." MBA provided:
- Frameworks for customer discovery and market sizing
- Financial modeling for unit economics
- Operations thinking for system design
- Strategy coursework that changed how I approach technical problems

This project exists at that intersection: engineering execution informed by business education.

---

## Contact

**Chandranshu Kumar**
- Email: chandranshukumar01@gmail.com
- GitHub: [@Chandranshukumar01](https://github.com/Chandranshukumar01)

**For Hiring Managers:** This is one of 4 projects built during MBA. Happy to walk through any of them.

---

*Built during MBA program. Deployed. Seeking real-world validation.*
