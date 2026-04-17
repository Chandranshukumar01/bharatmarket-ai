# BharatMarket AI - On-Call Rotation

**Version**: 1.0  
**Effective Date**: April 4, 2026  
**Status**: ACTIVE

---

## On-Call Structure

### Primary On-Call (Weekdays 9AM-9PM IST)
| Role | Contact | Escalation Time |
|------|---------|-----------------|
| Primary | engineering-lead@bharatmarket.ai | Immediate |
| Backup | sre-lead@bharatmarket.ai | 15 minutes |
| Escalation | cto@bharatmarket.ai | 30 minutes |

### Night/Weekend Coverage
| Role | Contact | Escalation Time |
|------|---------|-----------------|
| Primary | sre-oncall@bharatmarket.ai | Immediate |
| Backup | engineering-lead@bharatmarket.ai | 30 minutes |
| Escalation | cto@bharatmarket.ai | 1 hour |

---

## Escalation Matrix

### P0 (Critical - Page Immediately)
- **Criteria**: Service down, data loss, security breach
- **Response SLA**: 5 minutes acknowledgement, 15 minutes action
- **Escalation path**: Primary → Backup (15min) → CTO (30min)

### P1 (High - Page Within 15 min)
- **Criteria**: Major feature degraded, significant performance impact
- **Response SLA**: 15 minutes acknowledgement, 1 hour action
- **Escalation path**: Primary → Backup (30min) → CTO (1hr)

### P2 (Medium - Business Hours)
- **Criteria**: Minor feature issue, non-critical alert
- **Response SLA**: 4 hours acknowledgement, 24 hours action
- **Escalation path**: Ticket assignment → Primary → Manager

---

## Current Rotation (Week of April 4, 2026)

| Period | Primary | Backup | Status |
|--------|---------|--------|--------|
| Apr 4-11 | engineering-lead | sre-lead | ACTIVE |
| Apr 11-18 | sre-lead | engineering-lead | SCHEDULED |
| Apr 18-25 | engineering-lead | sre-lead | SCHEDULED |

---

## Handoff Procedure

1. **Pre-shift** (30 min before):
   - Check all alerts from previous shift
   - Review ongoing incidents
   - Verify contact methods working

2. **During shift**:
   - Acknowledge alerts within SLA
   - Document all actions in incident log
   - Update status page for user-facing issues

3. **Post-shift** (30 min after):
   - Handoff any unresolved issues
   - Document lessons learned
   - Update runbooks if needed

---

## Contact Methods

1. **PagerDuty**: Primary paging channel
2. **Slack #incidents**: Real-time coordination
3. **Phone**: +91-XXXXXXXXXX (backup if Slack down)
4. **Email**: oncall@bharatmarket.ai (for non-urgent)

---

## On-Call Runbook Quick Reference

| Scenario | First Action | Escalate If |
|----------|--------------|-------------|
| 5xx spike | Check `/health/ready`, check logs | > 10% error rate for 5 min |
| Latency spike | Check DB connection pool, Redis | p95 > 1000ms for 10 min |
| AI cost spike | Check token usage, rate limit | Cost > $100/hour |
| DB connection failure | Check PgBouncer, failover to replica | Not resolved in 5 min |

---

**Last Updated**: April 4, 2026  
**Next Rotation**: April 11, 2026
