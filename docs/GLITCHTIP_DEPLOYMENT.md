# GlitchTip Deployment Guide for BharatMarket AI

> **⚠️ REMINDER FOR LATER DEPLOYMENT (Do NOT push to GitHub)**
> 
> When you're ready to deploy GlitchTip (after Phases 1-5 are stable):
> 
> **Quick Deploy (5 minutes):**
> ```bash
> # Option A: Render Blueprint (easiest)
> render blueprint apply infrastructure/render-glitchtip.yaml
> 
> # Option B: Docker Compose locally
> docker-compose -f infrastructure/glitchtip-docker-compose.yml up -d
> ```
> 
> **Then:**
> 1. Get DSN from GlitchTip UI → Copy to Render env vars as `GLITCHTIP_DSN`
> 2. Deploy BharatMarket AI → `git push origin main` (locally, NO GitHub push)
> 3. Done! Errors automatically tracked in GlitchTip dashboard
> 
> **Files ready:**
> - `backend/services/glitchtip_config.py` ✓
> - `infrastructure/glitchtip-render.dockerfile` ✓
> - `infrastructure/render-glitchtip.yaml` ✓
> - `infrastructure/glitchtip-docker-compose.yml` ✓
> 
> ---

## Overview

GlitchTip is a **free, open-source alternative to Sentry** for error tracking. It's Sentry SDK compatible - just change the DSN URL.

**Why GlitchTip?**
- ✅ **FREE** self-hosted (unlimited events)
- ✅ Sentry SDK compatible (no code changes needed)
- ✅ Runs on Render free tier (2GB RAM)
- ✅ Includes: Error tracking + Performance monitoring + Uptime monitoring
- ✅ Lightweight (easier than Sentry's complex self-hosted stack)

---

## Quick Start (2 Options)

### Option 1: Self-Hosted on Render (RECOMMENDED - Free Forever)

**Step 1: Create GlitchTip Instance**
```bash
# Using Render Blueprint
render blueprint apply infrastructure/render-glitchtip.yaml
```

Or manually:
1. Go to [Render Dashboard](https://dashboard.render.com/)
2. Click "New" → "Blueprint"
3. Connect your repo
4. Select `infrastructure/render-glitchtip.yaml`
5. Deploy

**Step 2: Get Your DSN**
1. Wait for GlitchTip to deploy (takes ~2 minutes)
2. Visit your GlitchTip URL (e.g., `https://bharatmarket-glitchtip.onrender.com`)
3. Create an account and organization
4. Create a new project "BharatMarket AI"
5. Copy the DSN (looks like: `https://public@bharatmarket-glitchtip.onrender.com/1`)

**Step 3: Configure BharatMarket AI**
```bash
# In your .env file or Render environment variables:
GLITCHTIP_DSN=https://public@bharatmarket-glitchtip.onrender.com/1
```

**Step 4: Deploy BharatMarket AI**
```bash
git push origin main  # Triggers CI/CD deploy
```

### Option 2: GlitchTip Hosted (1,000 events/month free)

**Step 1: Sign Up**
1. Go to [app.glitchtip.com](https://app.glitchtip.com)
2. Create free account
3. Create project
4. Copy DSN

**Step 2: Configure**
```bash
# In your .env file:
GLITCHTIP_DSN=https://xxx@app.glitchtip.com/1
```

---

## Files Created

```
infrastructure/
├── glitchtip-render.dockerfile       # GlitchTip web service
├── glitchtip-worker-render.dockerfile  # Background worker
├── glitchtip-docker-compose.yml       # Local Docker Compose
└── render-glitchtip.yaml              # Render Blueprint

backend/services/
└── glitchtip_config.py                # SDK configuration helper
```

---

## Configuration Options

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GLITCHTIP_DSN` | Your GlitchTip DSN | None (required) |
| `SENTRY_DSN` | Alternative: Sentry DSN | None |
| `GLITCHTIP_TRACES_SAMPLE_RATE` | % of transactions to track | 0.1 (10%) |
| `GLITCHTIP_PROFILES_SAMPLE_RATE` | % of profiles to capture | 0.1 (10%) |

### Example .env

```env
# Self-hosted GlitchTip on Render
GLITCHTIP_DSN=https://public@bharatmarket-glitchtip.onrender.com/1
GLITCHTIP_TRACES_SAMPLE_RATE=0.1
GLITCHTIP_PROFILES_SAMPLE_RATE=0.1
```

---

## Testing Error Tracking

### 1. Trigger a Test Error

```python
# In your code, intentionally cause an error:
@app.get("/test-error")
def test_error():
    1 / 0  # This will be captured by GlitchTip
```

Or use the SDK directly:
```python
import sentry_sdk
sentry_sdk.capture_message("Test message from BharatMarket AI")
```

### 2. Verify in Dashboard

1. Visit your GlitchTip URL
2. Go to your project
3. You should see the error appear within seconds

---

## Comparison: GlitchTip vs Sentry

| Feature | GlitchTip Self-Hosted | Sentry Free Tier |
|---------|----------------------|------------------|
| **Cost** | FREE forever | FREE (5k errors) |
| **Events** | Unlimited | 5,000/month |
| **Users** | Unlimited | 1 user |
| **Performance** | ✅ Included | ✅ Included |
| **Uptime** | ✅ Included | ❌ Not included |
| **Hosting** | You control | Sentry-hosted |
| **Setup** | 5 min on Render | Instant |
| **Maintenance** | Minimal | None |

---

## Troubleshooting

### GlitchTip not receiving errors?

1. Check DSN is set correctly:
   ```bash
   echo $GLITCHTIP_DSN
   ```

2. Verify SDK initialization in logs:
   ```
   "Error tracking initialized (GlitchTip/Sentry)"
   ```

3. Test with direct capture:
   ```python
   import sentry_sdk
   sentry_sdk.capture_exception(Exception("Test"))
   ```

### GlitchTip deployment failing?

1. Check Render logs for PostgreSQL connection
2. Ensure `DATABASE_URL` and `REDIS_URL` are set
3. Verify `SECRET_KEY` is generated

---

## Next Steps

1. ✅ Deploy GlitchTip (Option 1 or 2)
2. ✅ Copy DSN to BharatMarket AI environment
3. ✅ Deploy BharatMarket AI
4. ✅ Test error tracking
5. ✅ Add team members to GlitchTip
6. ✅ Set up alerts (email/Slack) in GlitchTip UI

---

## Resources

- [GlitchTip Documentation](https://glitchtip.com/documentation/)
- [GlitchTip GitHub](https://github.com/glitchtip/glitchtip)
- [Sentry Python SDK](https://docs.sentry.io/platforms/python/)
- [Render Blueprints](https://render.com/docs/blueprint-spec)

---

**Need Help?**

The code is already configured. Just deploy GlitchTip and add the DSN. The app will automatically start tracking errors!
