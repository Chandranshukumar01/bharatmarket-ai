# 🚨 INCIDENT MODE ROUTER

> **STOP.** Do not think about "which document to open". 
> Answer one question: **What MODE are you in right now?**

---

## 🚀 EXECUTABLE INCIDENT SYSTEM (Primary)

> **DO NOT READ DOCS UNDER STRESS. RUN THE COMMANDER.**

From the repository root, execute the Incident Commander:
```bash
python scripts/incident_commander.py
```
This interactive checklist will automatically route you through the exact state machine for:
- 🛑 **MODE 1**: Service Down (Mitigation)
- ⚠️ **MODE 2**: Degraded / Slow (Triage)
- 📡 **MODE 3**: Unknown Alert (Signal Mapping)

---

## 🗺️ Manual Routing (Fallback Only)

If the script cannot be executed, follow these manual links:

## 🛑 MODE 1: SERVICE DOWN
**Trigger**: User impact confirmed (API 500s, DB unreachable, timeouts).
**Action**: **Fix Immediately. No debugging allowed.**
→ **GO DIRECTLY TO**: [INCIDENT_RESPONSE.md - Mitigation Path](./INCIDENT_RESPONSE.md#3-find-runbook--mitigate)

## ⚠️ MODE 2: DEGRADED / SLOW
**Trigger**: Unclear impact, partial failure, or latency spikes.
**Action**: **Diagnose, then act or escalate.**
→ **GO DIRECTLY TO**: [INCIDENT_RESPONSE.md - Triage Path](./INCIDENT_RESPONSE.md#1-detect--verify-impact)

## 📡 MODE 3: UNKNOWN ALERT
**Trigger**: Pager/Alert fired, but system status is unknown.
**Action**: **Map the signal, then route to Mode 1 or Mode 2.**
→ **GO DIRECTLY TO**: [observability-alerts.md](./observability-alerts.md)

---

### 🛡️ Post-Mitigation (Strict Boundary)

> **RULE: TROUBLESHOOTING IS FORBIDDEN UNTIL MITIGATION IS COMPLETE.**

If (and ONLY if) the bleeding has stopped (Mode 1 is mitigated), you may proceed to Root Cause Analysis:
→ **GO TO**: [../TROUBLESHOOTING.md](../TROUBLESHOOTING.md)
