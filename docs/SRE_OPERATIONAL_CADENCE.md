# SRE Operational Cadence - Weekly Schedule

Daily and weekly operational schedule for production reliability engineering.

## Daily Operations

### Morning (9:00 AM - 9:30 AM) - On-Call Handoff

**Attendees:** Off-going on-call, On-coming on-call

**Agenda:**
1. Review overnight alerts (any P0/P1?)
2. Check error budget status
3. Handoff active incidents
4. Review deployment timeline

**Commands:**
```bash
# Check overnight alerts
tail -100 logs/alerts.log | grep -E "P0|P1|critical"

# Error budget status
python scripts/error_budget_governor.py --show

# Recent deployments
python scripts/deployment_annotator.py --timeline | head -20
```

### Mid-Day (1:00 PM) - Health Check

**Duration:** 5 minutes

**Tasks:**
- [ ] Review current SLO compliance
- [ ] Check for any new P2 alerts
- [ ] Verify CI/CD pipeline health
- [ ] Quick smoke test if any deployments

**Commands:**
```bash
# Quick health check
python scripts/smoke_tests.py

# Pipeline status
python scripts/ci_health_check.py --report

# Metrics snapshot
python -c "from monitoring.metrics import metrics; print(metrics.snapshot())"
```

### Evening (5:00 PM) - End of Day Summary

**Duration:** 5 minutes

**Tasks:**
- [ ] Document any incidents in log
- [ ] Update incident status if ongoing
- [ ] Prepare handoff notes
- [ ] Set up monitoring for night

**Commands:**
```bash
# Generate daily summary
python -m monitoring.reliability_cli report

# Check open action items
python scripts/post_mortem_manager.py --summary
```

## Weekly Operations

### Monday: Weekly Reliability Review (10:00 AM)

**Duration:** 30 minutes  
**Attendees:** QA Lead, SRE Lead, Engineering Manager

**Full Agenda:**
1. **Incident Review (10 min)**
   - Review all incidents from last week
   - For each: caught by tests? root cause? action items?
   - Calculate weekly catch rate

2. **SLO & Error Budget Review (10 min)**
   - Review all SLO compliance
   - Check error budget burn rates
   - Deployment pace decision (halt/proceed/caution)

3. **Alert Quality Review (5 min)**
   - Count alerts fired vs actionable
   - Tune noisy thresholds
   - Update runbooks as needed

4. **Pipeline Health (3 min)**
   - CI/CD success rates
   - Test suite health
   - Flaky test review

5. **Action Planning (2 min)**
   - Assign action items
   - Set priorities for week

**Commands:**
```bash
# Full weekly review
python -m monitoring.reliability_cli report
python scripts/error_budget_governor.py --show
python scripts/ci_health_check.py --report
python scripts/post_mortem_manager.py --summary

# Check test priorities
python -m monitoring.reliability_cli priorities
```

**Output:** Weekly reliability report document

### Tuesday: Alert Tuning & Threshold Review

**Duration:** 1 hour  
**Owner:** SRE Lead

**Tasks:**
1. Review all alerts fired in last 7 days
2. Categorize: actionable vs noise
3. Tune thresholds for noisy alerts
4. Update runbooks for unclear alerts

**Commands:**
```bash
# Get tuning recommendations
python scripts/threshold_tuner.py --recommendations

# Show current baselines
python scripts/threshold_tuner.py --show-baselines

# Tune specific metric
python scripts/threshold_tuner.py --collect --metric error_rate
python scripts/threshold_tuner.py --tune --metric error_rate --type upper --sensitivity medium
```

### Wednesday: Error Budget Governance

**Duration:** 30 minutes  
**Owner:** Engineering Manager + SRE Lead

**Tasks:**
1. Calculate current error budget status
2. Review burn rates by SLO
3. Make deployment pace decision
4. Plan reliability work if budgets low

**Commands:**
```bash
# Update and review budgets
python scripts/error_budget_governor.py --update
python scripts/error_budget_governor.py --show

# Deployment decision
python scripts/error_budget_governor.py --decision
```

**Decision Matrix:**
| Budget Status | Deployment Policy | Focus |
|-------------|-------------------|-------|
| Healthy (>50%) | Normal velocity | Features + Reliability |
| At Risk (10-50%) | Caution mode | Reliability priority |
| Exhausted (<10%) | Halt non-critical | Reliability only |

### Thursday: CI/CD & Pipeline Optimization

**Duration:** 1 hour  
**Owner:** DevOps + QA Lead

**Tasks:**
1. Review CI/CD metrics
2. Identify flaky tests
3. Optimize slow tests
4. Update pipeline configurations

**Commands:**
```bash
# CI health deep dive
python scripts/ci_health_check.py --report

# Check test performance
grep -r "slow" tests/ || echo "No slow markers found"

# Review recent failures
python scripts/ci_health_check.py --recent-failures
```

### Friday: Deployment Preparation & Documentation

**Duration:** 1 hour  
**Owner:** Release Engineer

**Tasks:**
1. Review planned deployments for next week
2. Annotate deployments in monitoring
3. Update deployment runbooks
4. Prepare rollback procedures

**Commands:**
```bash
# Record deployment
python scripts/deployment_annotator.py --record \
    --version v2.0.2 \
    --changes "Performance optimization" \
    --type canary \
    --by "release-engineer"

# View deployment stats
python scripts/deployment_annotator.py --stats
```

## Monthly Operations

### Week 1: Strategic Review

**Duration:** 2 hours  
**Attendees:** CTO, Engineering Manager, QA Lead, SRE Lead

**Focus:**
- Reliability trends over last month
- Error budget analysis
- SLO compliance review
- Strategic improvements

### Week 2: Deep Dive Analysis

**Duration:** 4 hours  
**Attendees:** Technical team

**Focus:**
- Architecture review
- Performance optimization
- Test effectiveness analysis
- Tool evaluation

### Week 3: Policy & Process Updates

**Duration:** 2 hours  
**Attendees:** QA + SRE team

**Focus:**
- Update freeze policy if needed
- Review runbooks
- Update SLOs based on data
- Process improvements

### Week 4: Incident Analysis

**Duration:** 2 hours  
**Attendees:** All engineers

**Focus:**
- Review all incidents from month
- Pattern analysis
- Test coverage gaps
- System improvements

## Quarterly Operations

### Q1: Reliability Roadmap

**Duration:** 1 day  
**Attendees:** Leadership + Technical teams

**Focus:**
- Set reliability goals for quarter
- Allocate engineering resources
- Major architecture decisions
- Tool investments

### Q2-Q4: Progress Reviews

**Duration:** Half day  
**Attendees:** Leadership

**Focus:**
- Review progress against goals
- Adjust priorities
- Celebrate wins
- Plan next quarter

## Special Operations

### On Incident (Immediate)

**Within 5 minutes:**
1. Acknowledge alert
2. Assess severity (P0/P1/P2/P3)
3. Begin mitigation per ALERT_RESPONSE_GUIDE.md

**Within 1 hour:**
1. Document incident in log
2. Record in reliability system
3. Notify stakeholders

**Within 48 hours:**
1. Complete blameless post-mortem
2. Identify action items
3. Create regression tests if needed

**Commands:**
```bash
# Record incident immediately
python -m monitoring.reliability_cli record-incident \
    --severity P1 \
    --component circuit_breaker \
    --root-cause "Redis timeout" \
    --symptoms "Circuit stuck open" \
    --test-caught false

# Create post-mortem
python scripts/post_mortem_manager.py --create \
    --incident INC-2026-0001 \
    --title "Redis Timeout Caused Circuit Breaker Open" \
    --severity P1 \
    --by "oncall-engineer"
```

### On Deployment (Per deploy)

**Pre-deploy:**
1. Check error budget status
2. Review deployment runbook
3. Announce in #deployments

**During deploy:**
1. Run smoke tests
2. Monitor metrics
3. Watch for alerts

**Post-deploy:**
1. Validate with smoke tests
2. Monitor for 2 hours
3. Annotate deployment
4. Close monitoring if stable

**Commands:**
```bash
# Pre-deploy check
python scripts/error_budget_governor.py --decision

# Deploy and validate
python scripts/smoke_tests.py
python scripts/production_monitor.py &

# Annotate
python scripts/deployment_annotator.py --record \
    --version v2.0.2 --changes "Fix applied"
```

## Success Metrics for Operations

| Metric | Target | Review Frequency |
|--------|--------|-----------------|
| Weekly review completion | 100% | Weekly |
| Alert actionability | >80% | Weekly |
| Post-mortem completion | 100% (within 48h) | Per incident |
| Error budget compliance | >90% | Weekly |
| CI/CD success rate | >95% | Weekly |
| Mean time to acknowledge | <5 min P0, <15 min P1 | Per alert |

## Calendar Integration

```
MONDAY          TUESDAY         WEDNESDAY       THURSDAY        FRIDAY
9:00  Handoff   9:00  Handoff   9:00  Handoff   9:00  Handoff   9:00  Handoff
10:00 Review    10:00 Tuning    10:00 Budget    10:00 CI/CD    10:00 Deploy
1:00  Health    1:00  Health    1:00  Health    1:00  Health    1:00  Health
5:00  Summary   5:00  Summary   5:00  Summary   5:00  Summary   5:00  Summary

Monthly: Week 1 Strategy, Week 2 Deep Dive, Week 3 Policy, Week 4 Analysis
Quarterly: Full day review
```

---

**Document:** SRE_OPERATIONAL_CADENCE.md  
**Owner:** SRE Lead  
**Effective:** 2026-04-07  
**Review:** Monthly
