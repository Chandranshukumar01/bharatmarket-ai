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

## Runbooks Index

### Observability & Performance
- **[observability-alerts.md](observability-alerts.md)** - Prometheus/Grafana alert responses
  - HighP99Latency / CriticalP999Latency
  - P999LatencySpike / P999TailLatencyDegradation
  - EventLoopBlocked / EventLoopLagAnomaly
  - HighErrorRate / CriticalErrorRate
  - Redis troubleshooting
  - HPA scaling issues
  - Pod crash debugging
  - OTel/Jaeger issues

- **[performance-issues.md](performance-issues.md)** - Performance optimization guide

### Core Services
- **[INC-001] Campaign Generation Service Down** - /campaigns/generate 500 errors
- **[INC-002] Database Connection Failures** - PostgreSQL timeouts
- **[INC-003] LLM API Rate Limiting** - Gemini/OpenAI 429 errors

## Operational Templates

For comprehensive operational documentation, see:

- **Production Readiness Checklist:** `docs/production-readiness-checklist.md`
  - 8-category pre-production review
  - Ownership, observability, SLOs, deployment, security

- **On-Call Runbook Template:** `docs/on-call-runbook-template.md`
  - Symptom-based incident response
  - Diagnostic commands and escalation paths
  - Post-incident procedures

---

*Last Updated: April 2026*
