# Weekly Reliability Review Runbook

Standard operating procedure for weekly quality reviews in Continuous Reliability Mode.

## Schedule
- **When:** Every Monday, 10:00 AM
- **Duration:** 30 minutes
- **Attendees:** QA Lead, Backend Lead, SRE (optional)

## Pre-Review Checklist

Before the meeting, run:

```bash
# 1. Generate reliability report
python -m monitoring.reliability_cli report

# 2. Check test suite health
python -m pytest tests/unit --co -q | tail -5

# 3. Review monitoring dashboard
# (Check Grafana for anomalies)

# 4. Review incident log
cat INCIDENT_LOG.md | grep "$(date +%Y-%m)" | wc -l
```

## Review Agenda (30 minutes)

### 1. Incident Review (10 min)
**Question:** What broke this week and why?

**Actions:**
- [ ] Review new incidents from INCIDENT_LOG.md
- [ ] For each incident:
  - Was it caught by existing tests? (YES/NO)
  - If NO: Is regression test created?
  - Root cause documented?
- [ ] Calculate weekly catch rate: ___%

**Decision:**
- If catch rate < 70% → Escalate to unfreeze discussion
- If new pattern emerging → Schedule deep dive

### 2. Metric Review (10 min)
**Question:** Are we trending in the right direction?

**Review:**
- [ ] Total incidents (target: downward trend)
- [ ] Error rate (target: <1%)
- [ ] P95 latency (target: <100ms)
- [ ] Cache hit rate (target: >70%)
- [ ] Circuit breaker state transitions (should be stable)

**Metric Check Command:**
```bash
python -c "from monitoring.metrics import metrics; print(metrics.snapshot())"
```

**Decision:**
- If any metric > threshold → Create action item
- If 3+ metrics degrading → Schedule architecture review

### 3. Test Suite Health (5 min)
**Question:** Is our safety net still effective?

**Review:**
- [ ] Unit test flakiness check: ___% (target: 0%)
- [ ] CI/CD duration: ___ min (target: <5 min)
- [ ] Any test failures in main branch?

**Command:**
```bash
python -m pytest tests/unit -v --tb=no | grep -E "passed|failed"
```

**Decision:**
- If flakiness > 1% → Identify and fix flaky tests
- If CI duration > 5 min → Investigate slowdown

### 4. Freeze Policy Compliance (3 min)
**Question:** Did we follow the rules?

**Review:**
- [ ] Any unit tests added? (should be 0)
- [ ] If tests added: Was it triggered by incident/feature/gap?
- [ ] Any tests deleted? (good - shows pruning)

**Decision:**
- If unauthorized test additions → Revert and educate
- If no deletions in 1 month → Schedule test pruning review

### 5. Action Items (2 min)
**Assign owners and deadlines:**

| Action | Owner | Due | Priority |
|--------|-------|-----|----------|
| | | | |

## Weekly Report Template

```markdown
## Weekly Reliability Report - YYYY-MM-DD

### Summary
- Week: YYYY-MM-DD to YYYY-MM-DD
- New Incidents: _
- Tests Added: _
- Tests Deleted: _
- Catch Rate: _%

### Incidents
| ID | Component | Severity | Caught by Tests | Action Taken |
|----|-----------|----------|-----------------|--------------|
| | | | | |

### Metrics Trend
- Error Rate: _% (trend: ↑/↓/→)
- P95 Latency: _ms (trend: ↑/↓/→)
- Cache Hit Rate: _% (trend: ↑/↓/→)

### Decisions
- [ ] Freeze maintained / [ ] Unfreeze triggered
- [ ] Tests pruned: YES/NO
- [ ] Deep dive scheduled: YES/NO

### Action Items
1. 
2. 
3. 

---
Reviewed by: _________________
Next Review: YYYY-MM-DD
```

## Escalation Triggers

**Immediately escalate if:**
- Catch rate drops below 60% for 2 weeks
- 3+ P0/P1 incidents in one week
- CI/CD duration > 10 minutes
- Unit test flakiness > 5%

**Escalation path:**
QA Lead → Engineering Manager → CTO

## Monthly Deep Dive (Extended Review)

**When:** Last Monday of month, 1 hour

**Additional agenda:**
1. Test effectiveness ranking (top 10 most valuable)
2. Risk reassessment by component
3. Policy review (freeze policy still appropriate?)
4. Quarterly planning alignment

## Quarterly Strategic Review

**When:** End of quarter, 2 hours

**Focus:**
- Incident trend analysis
- Test value ROI calculation
- Architecture evolution planning
- Policy version update (v2.0 → v2.1)

## Tools & Commands

```bash
# Quick status check
python -m monitoring.reliability_cli report

# Test suite status
python -m pytest tests/unit --tb=no -q

# Metric snapshot
python -c "from monitoring.metrics import metrics; print(metrics.export_prometheus_format())"

# Start production monitor
python scripts/production_monitor.py

# Record incident
python -m monitoring.reliability_cli record-incident \
    --severity P2 \
    --component circuit_breaker \
    --root-cause "example" \
    --symptoms "example" \
    --test-caught false
```

## Success Metrics for Reviews

| Metric | Target | Measurement |
|--------|--------|-------------|
| Review completion rate | 100% | Calendar tracking |
| Action item closure | >90% | Weekly tracking |
| Time to review | <30 min | Timer |
| Escalation rate | <10% | Incident tracking |

---

**Document:** WEEKLY_REVIEW_RUNBOOK.md  
**Owner:** QA Engineering Lead  
**Frequency:** Weekly (Mondays)  
**Last Updated:** 2026-04-07
