# Incident Response Guide

## 🚨 Severity Levels

| Level | Description | Example | Response Time |
|-------|-------------|---------|---------------|
| **P1** | **Critical Outage** | Site down, DB unreachable, Data loss | < 15 mins |
| **P2** | **Major Issue** | Core feature broken (e.g., Campaign gen fails) | < 1 hour |
| **P3** | **Minor Issue** | Non-critical bug, UI glitch, slow performance | < 4 hours |
| **P4** | **Trivial** | Typo, minor visual issue | Next sprint |

## 📞 Escalation Contacts

- **Primary On-Call**: Chandranshu Kumar (chandranshukumar01@gmail.com)
- **Secondary**: DevOps Team (devops@example.com)

## 🛠️ Response Procedures

### Phase 1: Assessment
1. **Verify**: Confirm the issue is real (check monitoring/logs).
2. **Classify**: Assign Severity Level (P1-P4).
3. **Communicate**: Post to internal status channel.

### Phase 2: Containment
- **Rollback**: If caused by recent deploy, rollback immediately.
- **Failover**: Switch to read-only mode or maintenance page if needed.

### Phase 3: Resolution
- **Fix**: Apply hotfix or configuration change.
- **Verify**: Ensure system is stable.

### Phase 4: Post-Incident
- **Review**: Conduct Post-Incident Review (PIR).
- **Action Items**: Create backlog tickets for prevention.

## 🔄 Rollback Procedures

### Frontend (Vercel)
1. Go to [Vercel Dashboard](https://vercel.com).
2. Select Project > Deployments.
3. Click on the last **Green** (successful) deployment.
4. Click "Instant Rollback".

### Backend (Render)
1. Go to [Render Dashboard](https://dashboard.render.com).
2. Select `bharatmarket-api`.
3. Go to "Events" or "Deployments".
4. Find previous working commit.
5. Click "Manual Deploy" -> "Deploy specific commit".

## 📝 Communication Templates

### Public Status Update
**Title**: Partial Service Disruption
**Message**: "We are currently experiencing issues with [Feature]. Our team is investigating. Core features remain operational."

### Resolution Update
**Title**: Service Restored
**Message**: "The issue with [Feature] has been resolved. All systems are operational. Thank you for your patience."
