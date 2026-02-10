# Production Runbook

## 📊 Monitoring & Observability

### Health Checks
- **Endpoint**: `https://bharatmarket-api.onrender.com/health`
- **Expected Response**: `{"status": "healthy", ...}`
- **Frequency**: Every 1-5 minutes (UptimeRobot/Pingdom)

### Grafana Dashboard
- **Location**: `/monitoring/grafana_dashboard.json`
- **Import**: Import this JSON into your Grafana instance.
- **Key Panels**:
  - Request Rate (Req/s)
  - Latency (p95)
  - Error Rate (%)
  - Active Users

### Key Metrics (Prometheus)
| Metric | Query | Alert Threshold |
|--------|-------|-----------------|
| **Request Rate** | `rate(http_requests_total[5m])` | > 100 req/s (DDOS?) |
| **Error Rate** | `rate(http_requests_total{status=~"5.."}[5m])` | > 1% |
| **Latency** | `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))` | > 2s |

## 🔔 Alerting Configuration

### Critical Alerts (PagerDuty/Email)
- **High Error Rate**: > 5% of requests failing for 5m
- **High Latency**: p95 > 5s for 5m
- **Replica Down**: `up == 0` for any service

### Warning Alerts (Slack/Email)
- **Disk Space**: Usage > 85%
- **Memory**: Usage > 85%

## 📜 Logging

### Render Logs
- Access via Render Dashboard > Logs
- Logs are structured JSON (where possible)
- Look for `level="error"` or `exc_info`

### Common Log Patterns
- `ConnectionRefusedError`: Database/Redis down.
- `PermissionsError`: Check file system permissions (rare in container).
- `ClerkAuthenticationError`: Check CLERK_SECRET_KEY.

## 🐛 Troubleshooting

### 1. Database Connection Failed
- **Symptom**: `/health` returns `postgres: error`.
- **Check**: Supabase dashboard for outage.
- **Action**: Check `DATABASE_URL` env var. Restart service.

### 2. CORS Errors
- **Symptom**: Frontend calls fail with CORS.
- **Action**: Verify `CORS_ORIGINS` in Render env vars includes `https://bharatmarket-ai.vercel.app`.

### 3. Cold Starts
- **Symptom**: First request takes 10-20s.
- **Action**: Upgrade to paid Render instance or use uptime monitor to keep awake.

## 🔄 Routine Maintenance

- **Database Backups**: Supabase handles auto-backups (Pro tier allows PITR).
- **Token Rotation**: Rotate `API_KEY` and Service Tokens quarterly.
- **Dependency Updates**: Run `pip install -U -r requirements.txt` and test monthly.
