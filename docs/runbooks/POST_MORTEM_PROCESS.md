# Post-Mortem Process

**Version**: 1.0  
**Date**: April 4, 2026  
**Status**: ACTIVE

---

## When to Conduct Post-Mortem

**Required**:
- P0 incident (service down, data loss)
- Error budget exhausted (>100% consumed)
- Any incident with user impact > 1000 users
- Security incident

**Recommended**:
- P1 incident with > 30 minute duration
- Repeated incident (same root cause within 30 days)
- Near-miss (potential P0 that was caught early)

---

## Timeline

| Phase | Timeframe | Owner |
|-------|-----------|-------|
| Incident ends | T+0 | On-call |
| Post-mortem scheduled | Within 24 hours | SRE Lead |
| Data collection | Before meeting | On-call + SRE |
| Post-mortem meeting | Within 5 business days | SRE Lead |
| Action items assigned | Within 24 hours of meeting | Engineering Lead |
| Public post-mortem published | Within 7 days | Engineering Lead |

---

## Post-Mortem Template

### Header
```
Incident: [ID] - [Brief Title]
Date: [YYYY-MM-DD]
Duration: [X hours Y minutes]
Severity: [P0/P1/P2/P3]
Impact: [X users affected, $Y revenue impact]
```

### Summary
- What happened (2-3 sentences)
- User impact (who, what, how many)
- Root cause (high-level)

### Timeline (Minute-by-Minute)
| Time | Event | Note |
|------|-------|------|
| 09:00 | Deploy v1.2.3 | Normal deploy |
| 09:15 | Alert fired | Latency spike detected |
| 09:18 | On-call ack | engineering-lead |
| ... | ... | ... |

### Root Cause Analysis (5 Whys)
1. **Why** did latency spike? → Database connections exhausted
2. **Why** were connections exhausted? → Long-running query
3. **Why** was query long-running? → No query timeout set
4. **Why** no timeout? → Configuration oversight during setup
5. **Why** oversight? → Missing connection pool SLO

### Impact Assessment
- **Users affected**: X
- **Requests failed**: Y
- **Revenue impact**: $Z
- **Data integrity**: Yes/No

### What Went Well
1. [Detection was fast]
2. [Communication was clear]
3. [Rollback worked]

### What Went Wrong
1. [Detection was late]
2. [Runbook was outdated]
3. [Escalation was slow]

### Action Items
| ID | Action | Owner | Due | Priority |
|----|--------|-------|-----|----------|
| 1 | Add connection pool alert | SRE | Apr 7 | P0 |
| 2 | Update runbook | Engineering | Apr 11 | P1 |

### Lessons Learned
- Technical: [What we learned technically]
- Process: [What we learned about our process]
- Cultural: [What we learned about our team]

### Attachments
- Grafana dashboard screenshots
- Log excerpts
- Slack conversation exports

---

## Blameless Culture Rules

### ✅ DO
- Focus on system failures, not human error
- Assume good intent
- Look for process improvements
- Share widely (build organizational knowledge)

### ❌ DON'T
- Name and shame individuals
- Use "should have" or "could have"
- Skip post-mortem for "minor" incidents
- Keep post-mortems private

---

## Review & Follow-Up

**Weekly Post-Mortem Review**:
- Review all incidents from previous week
- Check action item completion
- Identify patterns (recurring issues)

**Monthly Reliability Review**:
- Error budget status
- Action item completion rate
- Incident trend analysis

---

## Tools & Resources

- **Template**: `docs/templates/post-mortem-template.md`
- **Log Analysis**: Grafana + Loki
- **Incident Timeline**: PagerDuty timeline
- **Communication**: Slack #incidents channel

---

**Last Updated**: April 4, 2026  
**Next Review**: May 4, 2026
