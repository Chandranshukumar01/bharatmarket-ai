# BharatMarket AI - Incident Response Runbooks

## Severity Levels

- **P0 (Critical)**: Complete service outage, data loss, security breach
- **P1 (High)**: Major feature degradation, significant performance impact
- **P2 (Medium)**: Minor feature issues, partial degradation
- **P3 (Low)**: Cosmetic issues, non-urgent bugs

## Response Times (SRE Standards 2026)

| Severity | MTTA (Acknowledge) | MTTR (Resolve) | 
|----------|-------------------|----------------|
| P0 | 5 minutes | 1 hour |
| P1 | 15 minutes | 4 hours |
| P2 | 30 minutes | 24 hours |
| P3 | 2 hours | 72 hours |

## Runbooks

### [INC-001] Campaign Generation Service Down

**Symptoms**: 
- /campaigns/generate returns 500 errors
- Error rate > 1%
- Latency > 10 seconds

**Detection**: Prometheus alert `campaign_generation_error_rate > 0.01`

**Response Steps**:
1. Check Gemini API status (https://status.generativeai.google/)
2. Verify API key validity in Doppler
3. Check Redis connection for rate limiting
4. Switch to fallback LLM (OpenAI) if needed
5. Enable demo mode if all LLMs fail

**Escalation**: Escalate to AI Team Lead if not resolved in 30 minutes

---

### [INC-002] Database Connection Failures

**Symptoms**:
- PostgreSQL connection timeouts
- 500 errors on all DB operations
- Connection pool exhausted

**Detection**: Prometheus alert `postgres_connection_errors > 0`

**Response Steps**:
1. Check Render dashboard for PostgreSQL status
2. Verify DATABASE_URL in Doppler
3. Check connection pool size (currently 20)
4. Restart backend service to reset connections
5. If persistent, check for connection leaks in code

**Escalation**: Escalate to Platform Team Lead

---

### [INC-003] LLM API Rate Limiting

**Symptoms**:
- Gemini API returning 429 errors
- Campaign generation slow/failing
- Budget manager alerts

**Detection**: Prometheus alert `gemini_rate_limit_hits > 0`

**Response Steps**:
1. Check current usage vs quota in Google Cloud Console
2. Enable request queuing in Redis
3. Switch to fallback LLM (OpenAI)
4. Implement circuit breaker if needed
5. Review and optimize prompt token usage
