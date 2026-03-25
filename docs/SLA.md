# Service Level Agreement (SLA) & Operational Posture

## 1. Uptime Strategy

BharatMarket AI operates with a "Graceful Degradation" philosophy. Because we leverage free-tier and cost-optimized cloud services during the pilot phase, 100% true high-availability is not guaranteed.

### 1.1 Keepalive Mechanism
To prevent the Render free-tier backend from spinning down after 15 minutes of inactivity, we use a GitHub Actions keepalive cron (`.github/workflows/keepalive.yml`).
This action runs every 10 minutes and pings the `/health` endpoint. This guarantees:
- **Backend API:** Remains warm, preventing 50-second cold start penalties.
- **Database (Supabase):** Connection pools remain active, preventing sleep mode.

## 2. Expected Availability

- **Frontend (Vercel):** 99.99% (Edge Network)
- **Backend (Render Free Tier):** ~99% (Subject to monthly free-tier limits and occasional restarts)
- **Database (Supabase Free):** ~99.5% (Paused only if no connections for 7 days, prevented by keepalive)

## 3. Incident Response

In the event of API failures, the frontend gracefully degrades:
- Analytics dashboards default to cached or last-known states.
- Error boundaries catch localized crashes, preventing blank screens.
- Keepalive workflow logs provide a first-line audit trail for backend health.

*This posture will be upgraded upon transitioning to paid production tiers.*
