# BharatMarket AI - Audit Schedule Configuration
## 3-Tier Security Audit Implementation

**Effective Date:** February 11, 2026  
**Review Cycle:** Quarterly  
**Owner:** Security Team

---

## Overview

This document defines the automated audit schedule for BharatMarket AI's 3-tier security methodology:

| Tier | Method | Frequency | Duration | Triggers |
|:-----|:-------|:----------|:---------|:---------|
| **1** | Tool-Assisted | Every commit | 2 hrs (automated) | Push, PR |
| **2** | Hybrid | Bi-weekly | 3.5 hrs | Schedule, Manual |
| **3** | Full Manual | Quarterly | 7 hrs | Schedule, Manual, Release |

---

## Tier 1: Tool-Assisted (Every Commit)

### Schedule
- **Trigger:** Every push to `main` or `develop`
- **Trigger:** Every pull request to `main`
- **Execution:** Automated via GitHub Actions

### Workflow File
```
.github/workflows/ci-cd.yml (lint job)
```

### Tools Executed
1. **Bandit** (Security scan - now fails build on issues)
2. **Ruff** (Linting - fails on errors)
3. **MyPy** (Type checking - advisory)

### Success Criteria
- [ ] Zero HIGH/CRITICAL Bandit issues
- [ ] Zero Ruff linting errors
- [ ] All security gates pass

### Time Investment
- **Per execution:** ~5 minutes (parallel)
- **Annual cost:** Automated (no manual time)

---

## Tier 2: Hybrid Audit (Bi-weekly)

### Schedule
- **Automatic:** Every 2 weeks (Monday 9:00 AM UTC)
  - Cron: `0 9 * * 1` (every Monday)
  - Bi-weekly filter applied in workflow logic
- **Manual:** Workflow dispatch available anytime

### Workflow File
```
.github/workflows/hybrid-audit.yml
```

### Execution Phases
1. **Phase 1:** Tool Scan (30 min)
   - Bandit, Ruff, MyPy execution
   - Report generation

2. **Phase 2:** Manual Triage (60 min)
   - Security lead reviews findings
   - Classifies true vs false positives
   - Documents acceptable patterns

3. **Phase 3:** Deep-Dive (90-120 min)
   - Targeted review of high-risk files:
     - `backend/api/clerk_auth.py`
     - `backend/api/middleware.py`
     - `backend/api/main.py`
     - `backend/api/routes/*.py`

### Success Criteria
- [ ] All CRITICAL issues remediated or documented
- [ ] False positives cataloged
- [ ] Risk register updated

### Time Investment
- **Per execution:** 3.5 hours
- **Annual cost:** 3.5 hrs × 26 = **91 hours**

---

## Tier 3: Full Manual Audit (Quarterly)

### Schedule
- **Automatic:** Quarterly (Jan, Apr, Jul, Oct)
  - First Monday of quarter at 9:00 AM UTC
  - Cron: `0 9 1-7 1,4,7,10 1`
- **Manual:** Workflow dispatch with custom scope
- **Release Gate:** Before every production release

### Workflow File
```
.github/workflows/full-manual-audit.yml
```

### Execution Phases (6 Phases, ~7 hours total)

| Phase | Focus Area | Duration | Files |
|:------|:-----------|:---------|:------|
| 1 | Entry Points & Security | 2 hrs | main.py, clerk_auth.py, middleware.py |
| 2 | API Routes | 1.5 hrs | campaigns.py, predictions.py, webhooks.py, emails.py, pdf.py |
| 3 | Business Logic | 2 hrs | services/*.py (7 files) |
| 4 | Models & Schemas | 1 hr | schemas.py, langgraph_workflow.py, db_models.py |
| 5 | Test Suite | 0.5 hrs | test_*.py (12 files) |
| 6 | Cross-Reference | 0.5 hrs | TODO audit, import integrity, config consistency |

### Deliverables
- [ ] Phase 1-6 checklists completed
- [ ] Full manual audit report
- [ ] Remediation tracking spreadsheet
- [ ] Production approval sign-off

### Success Criteria
- [ ] 8-dimension analysis complete for all 65 files
- [ ] Zero CRITICAL vulnerabilities
- [ ] All findings documented with file:line references
- [ ] Remediation plan created

### Time Investment
- **Per execution:** 7 hours
- **Annual cost:** 7 hrs × 4 = **28 hours**

---

## Total Annual Investment

| Tier | Frequency | Hours/Year | Cost |
|:-----|:----------|:-----------|:-----|
| 1 | Every commit | 0 (automated) | $0 |
| 2 | Bi-weekly | 91 | 2.3 weeks |
| 3 | Quarterly | 28 | 0.7 weeks |
| **TOTAL** | | **119 hours** | **3 weeks** |

**ROI:** Production-grade security with continuous monitoring

---

## Manual Triggers

### When to Trigger Manual Audits

**Outside Normal Schedule:**

1. **Security Incident Response**
   - Trigger: Full Manual audit immediately
   - Scope: Security-critical files only
   - Timeline: Within 24 hours

2. **Major Feature Release**
   - Trigger: Full Manual before production deploy
   - Scope: All files touched by feature + dependencies
   - Timeline: Before merge to main

3. **Third-Party Security Review**
   - Trigger: All tiers for external auditor
   - Scope: Complete methodology demonstration
   - Timeline: As requested

4. **Compliance Deadline**
   - Trigger: Full Manual audit
   - Scope: All 65 files per compliance requirements
   - Timeline: Per compliance schedule

### Trigger Commands

**GitHub Actions Workflow Dispatch:**
```bash
# Trigger Hybrid Audit
curl -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/repos/YOUR_ORG/bharatmarket-ai/actions/workflows/hybrid-audit.yml/dispatches \
  -d '{"ref":"main","inputs":{"audit_depth":"standard"}}'

# Trigger Full Manual Audit
curl -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/repos/YOUR_ORG/bharatmarket-ai/actions/workflows/full-manual-audit.yml/dispatches \
  -d '{"ref":"main","inputs":{"audit_scope":"all","reason":"Pre-production gate"}}'
```

**GitHub Web Interface:**
1. Navigate to Actions tab
2. Select workflow (hybrid-audit or full-manual-audit)
3. Click "Run workflow"
4. Select branch and parameters
5. Click "Run workflow"

---

## Notification Configuration

### Slack Integration

**Channel:** #security-audits

**Notifications:**
- Tier 1 failures (immediate)
- Tier 2 start/completion (bi-weekly)
- Tier 3 start/completion (quarterly)
- Critical findings (immediate)

**Configuration:**
```yaml
# Add to workflows
- name: Notify Slack
  uses: slackapi/slack-github-action@v1
  with:
    payload: |
      {"text": "🔒 Audit Complete: ${{ job.status }}"}
  env:
    SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}
```

### Email Notifications

**Recipients:**
- security-team@bharatmarket.ai
- dev-leads@bharatmarket.ai

**Schedule:**
- Weekly: Tier 1 summary
- Bi-weekly: Tier 2 detailed report
- Quarterly: Tier 3 executive summary

---

## Artifact Retention

### Storage Policy

| Tier | Artifacts | Retention |
|:-----|:----------|:----------|
| 1 | Bandit/Ruff reports | 30 days |
| 2 | Tool reports + audit notes | 90 days |
| 3 | All checklists + full report | 1 year |

### Access Control

- **Security Team:** Full access to all artifacts
- **Developers:** Access to Tier 1 reports
- **Management:** Access to Tier 3 executive summaries

---

## Escalation Procedures

### Critical Finding Response

**Within 1 Hour:**
1. Security lead notified
2. Incident response channel activated
3. Finding documented in security tracker

**Within 24 Hours:**
1. Triage completed
2. Remediation plan created
3. Fix assigned to developer

**Within 1 Week:**
1. Fix implemented
2. Verification completed
3. Documentation updated

### Workflow Failure Response

**Tier 1 Failure (CI/CD):**
1. Build blocked
2. Developer notified
3. Fix required before merge

**Tier 2/3 Failure:**
1. Security team notified
2. Manual review triggered
3. Timeline adjusted as needed

---

## Compliance Mapping

### SOC 2 Type II

| Control | Audit Tier | Evidence |
|:--------|:-----------|:---------|
| CC6.1 | Tier 1, 2, 3 | Tool reports, checklists |
| CC6.2 | Tier 2, 3 | Manual review records |
| CC7.2 | Tier 3 | Full audit reports |

### ISO 27001

| Control | Audit Tier | Evidence |
|:--------|:-----------|:---------|
| A.12.6.1 | Tier 1, 2 | Vulnerability scan reports |
| A.14.2.8 | Tier 3 | System architecture review |
| A.18.2.3 | Tier 2, 3 | Technical compliance check |

---

## Review and Maintenance

### Quarterly Review

**Review Date:** First Monday of quarter (with Tier 3 audit)

**Review Checklist:**
- [ ] Schedule effectiveness
- [ ] False positive rates
- [ ] Tool version updates
- [ ] Coverage gaps identification
- [ ] Time investment vs. findings ratio
- [ ] Stakeholder feedback

### Annual Assessment

**Metrics to Track:**
- Total vulnerabilities found by tier
- Time spent per tier
- Cost per vulnerability
- False positive rates
- Security incident correlation

---

## Quick Reference

### Audit Status Dashboard

```
Tier 1 (Tool-Assisted):     🟢 Active - Every commit
Tier 2 (Hybrid):           🟡 Next: [Date of next Monday]
Tier 3 (Full Manual):       🔵 Next: [First Monday of quarter]
```

### Emergency Contacts

| Role | Contact | Responsibility |
|:-----|:--------|:---------------|
| Security Lead | security-lead@company.com | Tier 2/3 execution |
| DevOps | devops@company.com | CI/CD maintenance |
| On-call | oncall@company.com | Critical findings |

### Documentation Links

- Audit Methodology: `docs/AUDIT_METHODOLOGY.md`
- Latest Report: `docs/project_management/deep-word-audit-report-v3-0.md`
- CI/CD Config: `.github/workflows/ci-cd.yml`
- Hybrid Workflow: `.github/workflows/hybrid-audit.yml`
- Full Manual Workflow: `.github/workflows/full-manual-audit.yml`

---

## Version History

| Version | Date | Changes | Author |
|:--------|:-----|:--------|:-------|
| 1.0 | 2026-02-11 | Initial 3-tier schedule implementation | Security Team |

---

*Document Classification: Internal*  
*Review Cycle: Quarterly with Tier 3 audit*
