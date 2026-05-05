# cron-job.org Keepalive Setup — BharatMarket AI

## Why external cron, not internal self-ping

Internal self-ping (an asyncio task hitting its own /health) does not prevent
Render from sleeping. Render measures inbound connections from its own load
balancer, not loopback traffic within the same process. An internal pinger
also generates fake access-log entries that pollute latency percentile tracking.

External cron-job.org is the correct tool: it is a real external HTTP client
that Render's infrastructure treats identically to a genuine user request.

---

## Setup (5 minutes, free)

### Step 1 — Create account
https://cron-job.org → Sign up (free, no credit card)

### Step 2 — Create Job A (primary)

| Field            | Value                                         |
|------------------|-----------------------------------------------|
| URL              | https://YOUR-APP.onrender.com/health          |
| Schedule         | Every 11 minutes                              |
| Method           | GET                                           |
| Timeout          | 30 seconds                                    |
| Failure notify   | ✅ Enable (use your email)                    |
| Disable after N  | Leave at default (25 failures)                |

### Step 3 — Create Job B (staggered redundancy)

Same settings as Job A, but offset the start time by 5–6 minutes.

**Why two jobs?**  
cron-job.org has no built-in retry-on-failure. If Job A fails once,
the next attempt is 11 minutes later → total gap = 22 minutes → Render sleeps.
Job B fires 5 minutes after Job A, giving an effective retry within the 15-min
sleep window.

```
Timeline example:
00:00  Job A fires  → OK
00:06  Job B fires  → OK
00:11  Job A fires  → FAILS (transient network issue)
00:17  Job B fires  → OK   ← Render stays awake
00:22  Job A fires  → OK
```

### Step 4 — Verify

After creating both jobs, check the execution history tab on cron-job.org.
You should see HTTP 200 responses. If you see 503 on first attempt, that is
the Render cold-start — subsequent pings should be 200.

---

## /health endpoint contract

The endpoint being pinged must:
- Return HTTP 200 (or any 2xx) within 30 seconds
- Perform NO expensive work (no AI calls, no DB migrations)
- Return a small JSON body (< 64 KB — cron-job.org truncates larger responses)

Current implementation in main.py satisfies all three requirements.

---

## Failure alert handling

cron-job.org sends an email when:
1. A job fails (non-2xx or timeout)
2. A job is auto-disabled (after 25 consecutive failures)

**If you get a failure email:**
1. Check Render dashboard — service may have crashed (not just sleeping)
2. Check /health manually from browser
3. If the job was auto-disabled, re-enable it manually on cron-job.org

**Optional: Discord/Telegram webhook**
cron-job.org does NOT natively support webhook-on-failure.
For richer alerting, add a small endpoint to your app:

```
GET /ping-relay
  → calls /health internally
  → if /health fails, POSTs to Discord webhook URL
  → cron-job.org calls /ping-relay instead of /health
```

This is optional complexity. Email alerts are sufficient for MVP stage.

---

## Resource usage

| Metric          | Value                        |
|-----------------|------------------------------|
| Pings per hour  | ~10 (2 jobs × 5/hr each)    |
| Pings per day   | ~240                         |
| Pings per month | ~7,200                       |
| Render cost     | $0 (counts as normal traffic)|
| cron-job.org    | $0 (fair usage, well within) |

Render's free tier allows any number of inbound requests — only sleep timeout
matters. This ping volume is ~0.003% of cron-job.org's documented fair-use limit.

---

## When to upgrade away from this

Stop using cron-job.org and upgrade to Render paid tier ($7/month) when:
- You have paying users who report cold-start complaints
- p95 latency SLA requires < 1s guaranteed
- Your app needs >1 dyno for horizontal scaling anyway

At that point Render paid = "always on" → cron-job.org becomes unnecessary.

---

## Environment variable

Set this on Render dashboard so the startup warmer knows the correct public URL:

```
PUBLIC_URL=https://YOUR-APP.onrender.com
```

This is read by `apps/backend/services/keepalive_service.py` → `StartupWarmer`.
