# Production Readiness Checklist

## BharatMarket AI - Production Readiness Review

**Service:** `<SERVICE_NAME>`  
**Team:** `<TEAM_NAME>`  
**Review Date:** `<DATE>`  
**Reviewers:** `<REVIEWER_NAMES>`

---

## 1. Ownership & On-Call

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 1.1 | Primary on-call owner identified | ⬜ | `<ONCALL_ROTATION_LINK>` | |
| 1.2 | Secondary/backup on-call defined | ⬜ | `<BACKUP_CONTACT>` | |
| 1.3 | Escalation path documented | ⬜ | `<ESCALATION_POLICY_LINK>` | |
| 1.4 | On-call handoff process established | ⬜ | `<HANDOFF_DOC>` | |
| 1.5 | Team trained on runbooks | ⬜ | Training completion tracked | |

**Owner Verification:**
- [ ] Service catalog entry: `<CATALOG_LINK>`
- [ ] Contact info in PagerDuty/Opsgenie: `<ALERTING_TOOL_LINK>`
- [ ] Slack channel for alerts: `#<ALERT_CHANNEL>`

---

## 2. Observability & Monitoring

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 2.1 | Prometheus metrics exposed | ⬜ | `http://<SERVICE>:<PORT>/metrics` | |
| 2.2 | Key metrics identified (RED method) | ⬜ | `<METRICS_DOC_LINK>` | Rate, Errors, Duration |
| 2.3 | Custom business metrics defined | ⬜ | `<BUSINESS_METRICS_LIST>` | |
| 2.4 | Grafana dashboard created | ⬜ | `<GRAFANA_DASHBOARD_LINK>` | |
| 2.5 | OpenTelemetry tracing enabled | ⬜ | `<JAEGER_UI_LINK>` | |
| 2.6 | Critical paths traced | ⬜ | Trace coverage > 80% | |
| 2.7 | Logs structured (JSON) | ⬜ | Log format verified | |
| 2.8 | Log aggregation configured | ⬜ | `<LOKI/KIBANA_LINK>` | |
| 2.9 | Health checks implemented | ⬜ | `/health/live`, `/health/ready` | |
| 2.10 | Profiling enabled (optional) | ⬜ | `<PARCA/PYROSCOPE_LINK>` | |

**Dashboard Checklist:**
- [ ] RED Method dashboard (Rate, Error, Duration)
- [ ] Infrastructure dashboard (CPU, Memory, Network)
- [ ] Tail Latency dashboard (p95, p99, p999)
- [ ] Business metrics dashboard
- [ ] SLO/Error Budget dashboard

---

## 3. SLOs & Alerting

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 3.1 | SLIs defined | ⬜ | `<SLI_DOCUMENT>` | |
| 3.2 | SLO targets set | ⬜ | `<SLO_TARGETS>` | e.g., 99.9% availability |
| 3.3 | Error budgets calculated | ⬜ | `<ERROR_BUDGET_CALC>` | |
| 3.4 | Alert rules configured | ⬜ | `<ALERTMANAGER_RULES>` | |
| 3.5 | Alert severity levels defined | ⬜ | critical/warning/info | |
| 3.6 | Runbooks linked to alerts | ⬜ | `<RUNBOOK_LINKS>` | |
| 3.7 | Alert routing configured | ⬜ | Slack/PagerDuty/Email | |
| 3.8 | On-call rotation integrated | ⬜ | `<PAGERDUTY_SCHEDULE>` | |
| 3.9 | Alert fatigue reviewed | ⬜ | < 5 alerts/day threshold | |
| 3.10 | Anomaly detection enabled | ⬜ | p999 spike detection | |

**SLO Examples:**
| Metric | Target | Measurement Window |
|--------|--------|-------------------|
| Availability | 99.9% | 30 days |
| p95 Latency | < 20ms | 5 minutes |
| p99 Latency | < 50ms | 5 minutes |
| Error Rate | < 0.1% | 5 minutes |

---

## 4. Deployment & Safety

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 4.1 | CI/CD pipeline configured | ⬜ | `<PIPELINE_LINK>` | |
| 4.2 | Automated tests pass | ⬜ | Test coverage > 80% | |
| 4.3 | Blue/green or canary deploys | ⬜ | `<DEPLOY_STRATEGY>` | |
| 4.4 | Feature flags available | ⬜ | `<FEATURE_FLAG_TOOL>` | |
| 4.5 | Rollback procedure tested | ⬜ | `<ROLLBACK_RUNBOOK>` | |
| 4.6 | Database migrations safe | ⬜ | Migration review complete | |
| 4.7 | Circuit breakers configured | ⬜ | `<CIRCUIT_BREAKER_CONFIG>` | |
| 4.8 | Rate limiting enabled | ⬜ | `<RATE_LIMIT_SETTINGS>` | |
| 4.9 | Resource limits set | ⬜ | CPU/memory requests/limits | |
| 4.10 | HPA configured | ⬜ | `<HPA_CONFIG>` | |

**Deployment Checklist:**
- [ ] Staging environment validated
- [ ] Production deployment checklist reviewed
- [ ] Rollback tested in staging
- [ ] Database backup verified before deploy
- [ ] Monitoring confirmed post-deploy

---

## 5. Security & Compliance

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 5.1 | Secrets management | ⬜ | Vault/Secrets Manager | |
| 5.2 | No hardcoded secrets | ⬜ | Code scan complete | |
| 5.3 | Network policies | ⬜ | `<NETWORK_POLICY>` | |
| 5.4 | RBAC configured | ⬜ | ServiceAccount perms | |
| 5.5 | TLS enabled | ⬜ | Certificate valid | |
| 5.6 | Security scan passed | ⬜ | `<SCAN_REPORT>` | |
| 5.7 | GDPR/privacy compliance | ⬜ | `<COMPLIANCE_DOC>` | |
| 5.8 | Audit logging | ⬜ | `<AUDIT_CONFIG>` | |

---

## 6. Documentation

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 6.1 | Architecture documented | ⬜ | `<ARCHITECTURE_DOC>` | |
| 6.2 | API documentation | ⬜ | `<SWAGGER/OPENAPI_LINK>` | |
| 6.3 | Runbooks complete | ⬜ | `<RUNBOOK_INDEX>` | |
| 6.4 | Operational procedures | ⬜ | `<OPS_PROCEDURES>` | |
| 6.5 | Troubleshooting guides | ⬜ | `<TROUBLESHOOTING_DOC>` | |
| 6.6 | FAQ for common issues | ⬜ | `<FAQ_DOC>` | |
| 6.7 | Dependency map | ⬜ | `<DEPENDENCY_DIAGRAM>` | |
| 6.8 | Contact list updated | ⬜ | `<CONTACT_ROSTER>` | |

---

## 7. Operational Resilience

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 7.1 | Chaos tests passing | ⬜ | `<CHAOS_TEST_RESULTS>` | |
| 7.2 | Load tests completed | ⬜ | `<LOAD_TEST_REPORT>` | |
| 7.3 | Failure modes enumerated | ⬜ | `<FMEA_DOC>` | |
| 7.4 | Graceful degradation | ⬜ | Fallbacks documented | |
| 7.5 | Data backup verified | ⬜ | `<BACKUP_VERIFICATION>` | |
| 7.6 | Disaster recovery tested | ⬜ | `<DR_TEST_RESULTS>` | |
| 7.7 | Multi-region ready | ⬜ | `<MULTI_REGION_PLAN>` | Optional |
| 7.8 | Data retention policy | ⬜ | `<RETENTION_POLICY>` | |

---

## 8. Capacity & Performance

| # | Criteria | Status | Evidence | Notes |
|---|----------|--------|----------|-------|
| 8.1 | Baseline performance | ⬜ | `<PERFORMANCE_BASELINE>` | |
| 8.2 | Capacity limits defined | ⬜ | `<CAPACITY_PLAN>` | |
| 8.3 | Scaling thresholds | ⬜ | HPA/VPA targets | |
| 8.4 | Cost monitoring | ⬜ | `<COST_DASHBOARD>` | |
| 8.5 | Resource quotas | ⬜ | Namespace quotas set | |

---

## Sign-Off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Tech Lead | | | |
| SRE Lead | | | |
| Product Owner | | | |
| Security Reviewer | | | |

---

## Post-Production

- [ ] First week monitoring intensified
- [ ] Weekly SLO review scheduled
- [ ] Incident response drills planned
- [ ] Runbook updates tracked
- [ ] Feedback loop established

**Template Version:** 1.0  
**Last Updated:** 2026-04-01
