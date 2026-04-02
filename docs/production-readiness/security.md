# Security Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Security Production Readiness Assessment

**Purpose**: This document verifies that the application meets enterprise security standards for handling Indian SME customer data, ensuring compliance with DPDPA 2025 (Digital Personal Data Protection Act) and industry best practices.

**Scope**:
- Application security (SAST/DAST scanning)
- Data protection (encryption in transit & at rest)
- Authentication & authorization (Clerk JWT)
- Secrets management (API keys, credentials)
- Dependency vulnerability management
- Infrastructure security (Docker, K8s)
- Compliance (DPDPA 2025)
- Audit logging & monitoring

**Operational Use**:
- Security audit evidence for compliance
- Incident response procedures
- Penetration testing scope
- Vulnerability management process

---

## 2. Threat Model

### 2.1 Threat Actors

| Actor | Motivation | Capability | Risk Level |
|-------|-----------|------------|------------|
| **Script Kiddies** | Defacement, reputation | Low (automated tools) | Medium |
| **Competitors** | Data theft, disruption | Medium (targeted attacks) | High |
| **Organized Crime** | Financial fraud, ransom | High (APT techniques) | High |
| **Nation State** | Economic intelligence | Very High (0-days) | Low (not target) |
| **Insider** | Data exfiltration | High (privileged access) | Medium |

### 2.2 STRIDE Threat Analysis

| Category | Threat | Mitigation | Status |
|----------|--------|-----------|--------|
| **Spoofing** | JWT token forgery | RS256 + JWKS validation | ✅ |
| **Tampering** | Request/response modification | TLS 1.3 + signature verification | ✅ |
| **Repudiation** | Action denial | Audit logging | ⚠️ |
| **Information Disclosure** | Data leak via logs | Structured logging, sanitization | ⚠️ |
| **Denial of Service** | API abuse | Rate limiting, circuit breakers | ✅ |
| **Elevation of Privilege** | Unauthorized admin access | RBAC (partial) | ⚠️ |

### 2.3 Attack Surface Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ATTACK SURFACE                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                   │
│  │   Frontend   │───▶│   Backend    │───▶│   Databases  │                   │
│  │  (Next.js)   │    │  (FastAPI)   │    │ (PostgreSQL) │                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                   │
│         │                   │                   │                           │
│    [XSS, CSRF]         [Injection]          [Data Leak]                      │
│    [Auth Bypass]       [Auth Bypass]        [Insider]                        │
│                                                                               │
│  External APIs: TimeGPT, Gemini, Clerk, WhatsApp, Email                      │
│  [API Key Leak] [MITM] [Rate Limit Abuse]                                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Encryption

### 3.1 Encryption in Transit

| Layer | Protocol | Implementation | Status |
|-------|----------|---------------|--------|
| **Client → Frontend** | HTTPS (TLS 1.3) | Vercel automatic | ✅ |
| **Frontend → Backend** | HTTPS (TLS 1.3) | Render + Cloudflare | ✅ |
| **Backend → PostgreSQL** | SSL/TLS | `sslmode=require` | ✅ |
| **Backend → Redis** | TLS | `rediss://` URL | ⚠️ Verify |
| **Backend → Neo4j** | Bolt + TLS | `bolt+s://` URL | ⚠️ Verify |
| **External APIs** | HTTPS | All services | ✅ |

### 3.2 Encryption at Rest

| Data Store | Encryption | Implementation | Status |
|------------|-----------|-----------------|--------|
| **PostgreSQL (Render)** | AES-256 | Managed by Render | ✅ |
| **Redis (Render)** | No encryption | Ephemeral cache | ⚠️ Acceptable |
| **Neo4j** | Depends on provider | Neo4j Aura/self-hosted | ⚠️ Verify |
| **ChromaDB** | No encryption | Local/SQLite files | ⚠️ Review |
| **SQLite L3 Cache** | No encryption | Local files | ⚠️ Review |
| **Application Logs** | No encryption | Text files | 🔴 Risk |

### 3.3 Key Management

| Key Type | Storage | Rotation | Status |
|----------|---------|----------|--------|
| **TLS Certificates** | Render/Vercel managed | Auto (90 days) | ✅ |
| **JWT Signing Keys** | Clerk JWKS endpoint | Clerk managed | ✅ |
| **API Keys (external)** | Environment variables | Manual | ⚠️ |
| **Database Credentials** | Environment variables | Manual | ⚠️ |
| **Encryption Keys** | Not implemented | N/A | ❌ |

---

## 4. Secrets Management

### 4.1 Secrets Inventory

| Secret | Location | Rotation Frequency | Last Rotated | Status |
|--------|----------|-------------------|--------------|--------|
| `GOOGLE_API_KEY` | Environment | Quarterly | <DATE> | ⚠️ |
| `OPENAI_API_KEY` | Environment | Quarterly | <DATE> | ⚠️ |
| `TIMEGPT_API_KEY` | Environment | Quarterly | <DATE> | ⚠️ |
| `CLERK_SECRET_KEY` | Environment | On compromise | <DATE> | ⚠️ |
| `DATABASE_URL` | Environment | On compromise | <DATE> | ⚠️ |
| `REDIS_URL` | Environment | On compromise | <DATE> | ⚠️ |
| `NEO4J_PASSWORD` | Environment | Quarterly | <DATE> | ⚠️ |
| `RESEND_API_KEY` | Environment | Quarterly | <DATE> | ⚠️ |
| `WEBHOOK_SECRET` | Environment | Quarterly | <DATE> | ⚠️ |
| `WHATSAPP_API_KEY` | Environment | Quarterly | <DATE> | ⚠️ |

### 4.2 Secrets Detection

**Tool**: detect-secrets ( Yelp )

```bash
# Scan for secrets
pip install detect-secrets
detect-secrets scan > .secrets.baseline
detect-secrets audit .secrets.baseline

# Pre-commit hook
pre-commit install
```

**Current Configuration**: `.secrets.baseline` exists but may need updating.

### 4.3 Secrets in Logs

| Risk | Mitigation | Status |
|------|-----------|--------|
| API keys in error messages | Pydantic error masking | ⚠️ Verify |
| Database URLs in traces | OTel span sanitization | ⚠️ Verify |
| JWT tokens in logs | Never log full tokens | ✅ |
| Passwords in auth flow | Not logged | ✅ |

---

## 5. SAST/DAST Scanning

### 5.1 Static Application Security Testing (SAST)

| Tool | Integration | Severity Filter | Status |
|------|-------------|-----------------|--------|
| **Bandit** | `ci-cd.yml:143-146` | MEDIUM+ | ✅ Running |
| **Ruff** | `ci-cd.yml:137` | All | ✅ Running |
| **MyPy** | `ci-cd.yml:140` | Type safety | ✅ Running |
| **CodeQL** | `codeql.yml` | All | ✅ Running |

**Bandit Configuration**:
```yaml
- name: Run Bandit
  run: |
    bandit -r backend/ -f json -o bandit-report.json -ii
    bandit -r backend/ -f screen -ii  # Only fail on MEDIUM+
```

**Evidence Required**:
- [ ] Latest Bandit report (no HIGH/CRITICAL)
- [ ] CodeQL scan results
- [ ] MyPy type coverage report

### 5.2 Dynamic Application Security Testing (DAST)

| Tool | Integration | Status |
|------|-------------|--------|
| **OWASP ZAP** | Not configured | ❌ Missing |
| **Burp Suite** | Manual only | ⚠️ Partial |
| **GitHub CodeQL (DAST)** | Not enabled | ❌ Missing |

**Recommended DAST Configuration**:
```yaml
# .github/workflows/dast.yml
name: DAST Scan
on:
  schedule:
    - cron: '0 3 * * 1'  # Weekly
jobs:
  zap_scan:
    runs-on: ubuntu-latest
    steps:
      - name: ZAP Baseline Scan
        uses: zaproxy/action-baseline@v0.12.0
        with:
          target: 'https://api.bharatmarket.ai'
          rules_file_name: '.zap/rules.tsv'
          cmd_options: '-a'
```

### 5.3 Container Security

| Tool | Integration | Scans | Status |
|------|-------------|-------|--------|
| **Trivy** | `container-security.yml` | FS + Image | ✅ Running |
| **Docker Scout** | Not configured | N/A | ❌ Missing |
| **Snyk Container** | Not configured | N/A | ❌ Missing |

**Trivy Configuration** (`container-security.yml`):
```yaml
- name: Run Trivy vulnerability scanner
  uses: aquasecurity/trivy-action@57a97c7
  with:
    scan-type: 'fs'
    scan-ref: '.'
    format: 'sarif'
    output: 'trivy-results.sarif'
```

---

## 6. Dependency Scanning

### 6.1 Software Bill of Materials (SBOM)

**Generation**:
```bash
# Generate SBOM
pip install cyclonedx-bom
cyclonedx-py -r -o sbom.json

# Or with pip-audit
pip install pip-audit
pip-audit --format=json --output=audit.json
```

**Evidence Required**:
- [ ] Current SBOM (sbom.json)
- [ ] Dependency tree (requirements.txt + lock)

### 6.2 Vulnerability Scanning

| Tool | Integration | Fail CI on | Status |
|------|-------------|-----------|--------|
| **pip-audit** | Not in CI | HIGH/CRITICAL | ⚠️ |
| **Safety** | `quality-gates.yml:241` | Warnings only | ⚠️ |
| **Snyk** | Not configured | N/A | ❌ |
| **Dependabot** | GitHub native | PRs created | ✅ |

**Safety Check** (doesn't fail CI):
```yaml
- name: Check dependencies with Safety
  run: safety check || echo "Safety check completed"
```

### 6.3 Known Vulnerabilities

From `npm_audit.txt` (frontend):
- Review and address any HIGH/CRITICAL findings
- Document accepted risks

From `safety check` / `pip-audit`:
- Run and document findings
- Create remediation plan

---

## 7. RBAC & Access Control

### 7.1 Role Definitions

| Role | Permissions | Status |
|------|------------|--------|
| **Anonymous** | Landing page only | ✅ |
| **Authenticated** | Own campaigns, own data | ✅ |
| **Admin** | All data, system config | ⚠️ (needs verification) |
| **API Client** | Scoped API key access | ❌ Not implemented |

### 7.2 Resource Ownership

| Resource | Ownership Check | Implementation | Status |
|----------|----------------|----------------|--------|
| **Campaign** | `campaign.user_id == current_user` | ⚠️ Verify | ⚠️ |
| **Analytics** | User's own data only | ⚠️ Verify | ⚠️ |
| **Settings** | User's own settings | ✅ Clerk managed | ✅ |
| **Admin Routes** | Admin role required | ⚠️ Verify | ⚠️ |

### 7.3 Audit Logging

| Event | Logged | Location | Retention |
|-------|--------|----------|-----------|
| **Login/Logout** | ✅ Clerk | Clerk dashboard | 30 days |
| **Campaign Create** | ⚠️ Partial | Application logs | 7 days |
| **Data Export** | ❌ No | N/A | N/A |
| **Admin Actions** | ⚠️ Partial | Application logs | 7 days |
| **API Key Usage** | ✅ Yes | Usage tracking | 90 days |
| **Consent Changes** | ✅ Yes | DPDPA audit table | 7 years |

---

## 8. Compliance Mapping

### 8.1 DPDPA 2025 (Digital Personal Data Protection Act)

| Principle | Requirement | Implementation | Evidence |
|-----------|-------------|----------------|----------|
| **Consent** | Explicit consent for processing | `backend/services/consent_manager.py` | ✅ |
| **Purpose Limitation** | Data used only for stated purpose | Campaign/analytics separation | ⚠️ Document |
| **Data Minimization** | Collect only necessary data | Form validation | ⚠️ Review |
| **Storage Limitation** | Delete when no longer needed | Retention policy | ❌ Define |
| **Security Safeguards** | Reasonable security measures | This document | ⚠️ |
| **Grievance Redressal** | User complaints handling | `grievance.py` repository | ✅ |
| **Data Principal Rights** | Access, correction, deletion | `data_principal_rights.py` | ✅ |
| **Breach Notification** | Notify within 72 hours | `breach_notification.py` | ✅ |
| **Data Audits** | Consent audit trail | `consent_audits` table | ✅ |

### 8.2 Other Compliance

| Regulation | Applicability | Status |
|------------|---------------|--------|
| **GDPR** | EU users | ⚠️ Assess |
| **PCI DSS** | If handling payments | N/A (not implemented) |
| **SOC 2** | Enterprise customers | ❌ Not certified |
| **ISO 27001** | Security certification | ❌ Not certified |

---

## 9. Security Headers & Configuration

### 9.1 HTTP Security Headers

| Header | Current Value | Target | Status |
|--------|---------------|--------|--------|
| `Strict-Transport-Security` | Vercel/Render default | `max-age=31536000; includeSubDomains` | ⚠️ |
| `Content-Security-Policy` | Not set | Strict CSP | 🔴 |
| `X-Frame-Options` | Not set | `DENY` | 🔴 |
| `X-Content-Type-Options` | Not set | `nosniff` | 🔴 |
| `Referrer-Policy` | Not set | `strict-origin-when-cross-origin` | 🔴 |
| `Permissions-Policy` | Not set | Minimal permissions | 🔴 |

### 9.2 CORS Configuration

```python
# backend/api/main.py:726-733
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,  # Must be explicit, not wildcard
    allow_origin_regex=cors_origin_regex,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=["*"],
)
```

**Security Check**: Wildcard + credentials = vulnerability (handled in code)

---

## 10. Penetration Testing Checklist

### 10.1 Web Application Testing

| Test | Tool/Method | Frequency | Last Run | Status |
|------|-------------|-----------|----------|--------|
| **SQL Injection** | sqlmap + manual | Quarterly | <DATE> | ⚠️ |
| **XSS** | XSSer + manual | Quarterly | <DATE> | ⚠️ |
| **CSRF** | Burp Suite | Quarterly | <DATE> | ⚠️ |
| **Authentication Bypass** | Manual | Quarterly | <DATE> | ⚠️ |
| **IDOR** | Manual | Quarterly | <DATE> | ⚠️ |
| **Rate Limiting** | Burp Intruder | Quarterly | <DATE> | ⚠️ |
| **API Abuse** | Custom scripts | Quarterly | <DATE> | ⚠️ |

### 10.2 Infrastructure Testing

| Test | Tool | Frequency | Status |
|------|------|-----------|--------|
| **Container Scan** | Trivy | Weekly | ✅ |
| **Dependency Scan** | Safety | Daily | ✅ |
| **SSL/TLS Scan** | SSL Labs | Weekly | ⚠️ |
| **DNS Security** | dnsrecon | Quarterly | ⚠️ |
| **Cloud Config** | Prowler | Monthly | ❌ |

---

## 11. Incident Response

### 11.1 Security Incident Classification

| Severity | Examples | Response Time | Escalation |
|----------|----------|---------------|------------|
| **P0 - Critical** | Data breach, RCE, mass compromise | 15 minutes | Immediate |
| **P1 - High** | Vulnerability exploitable, auth bypass | 1 hour | Within 4 hours |
| **P2 - Medium** | CVE with workaround, DoS possible | 24 hours | Within 48 hours |
| **P3 - Low** | Information disclosure, best practice | 7 days | Next sprint |

### 11.2 Response Playbook

```
1. DETECT
   - Alert from monitoring / Manual report
   - Log to security incident tracker

2. ASSESS
   - Classify severity
   - Identify scope (what data/systems affected)
   - Preserve evidence

3. CONTAIN
   - Isolate affected systems
   - Revoke compromised credentials
   - Block malicious IPs

4. ERADICATE
   - Patch vulnerability
   - Remove malware/backdoors
   - Verify clean state

5. RECOVER
   - Restore services
   - Verify functionality
   - Enhanced monitoring

6. POST-INCIDENT
   - Root cause analysis
   - Process improvements
   - Documentation update
```

---

## 12. Evidence Collection

### 12.1 Required Security Artifacts

| Artifact | Command/Location | Frequency | Owner |
|----------|-----------------|-------------|-------|
| **Bandit Report** | `bandit -r backend/ -f json` | Every PR | Security |
| **Trivy Scan** | GitHub Actions | Daily | Security |
| **Dependency Audit** | `pip-audit` | Weekly | Security |
| **Pen Test Report** | External vendor | Quarterly | Security |
| **Access Review** | Clerk dashboard | Monthly | Admin |
| **Incident Log** | Security tracker | Continuous | Security |

### 12.2 Evidence Storage

- `/docs/evidence/security/` - Static reports
- GitHub Security tab - Vulnerability alerts
- Clerk Dashboard - Auth events
- Render Logs - Infrastructure

---

## 13. Production Readiness Scorecard

| Category | Weight | Score | Target | Status |
|----------|--------|-------|--------|--------|
| **SAST Scanning** | 20% | 75 | 95% | 🟡 |
| **DAST Scanning** | 15% | 0 | 90% | 🔴 |
| **Dependency Mgmt** | 15% | 60 | 90% | 🟡 |
| **Secrets Mgmt** | 15% | 50 | 90% | 🔴 |
| **Encryption** | 15% | 80 | 95% | 🟡 |
| **Compliance** | 10% | 70 | 85% | 🟡 |
| **Incident Response** | 10% | 40 | 80% | 🔴 |
| **TOTAL** | 100% | **54** | **85%** | **🔴** |

---

## 14. Action Items & Owners

| ID | Action | Owner | Priority | Due Date | Status |
|----|--------|-------|----------|----------|--------|
| SEC-001 | Implement OWASP ZAP DAST scanning | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| SEC-002 | Configure strict CSP headers | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| SEC-003 | Implement secrets rotation policy | <OWNER> | P0 | <DATE> | 🔴 Not Started |
| SEC-004 | Add resource ownership enforcement | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| SEC-005 | Conduct penetration test | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| SEC-006 | Implement audit logging for all mutations | <OWNER> | P1 | <DATE> | 🔴 Not Started |
| SEC-007 | Achieve Bandit 100% clean | <OWNER> | P1 | <DATE> | 🟡 In Progress |
| SEC-008 | Document data retention policy | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| SEC-009 | Add security headers to all responses | <OWNER> | P2 | <DATE> | 🔴 Not Started |
| SEC-010 | Create incident response runbook | <OWNER> | P2 | <DATE> | 🔴 Not Started |

---

## 15. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Security Lead | | | |
| CTO/Engineering Lead | | | |
| Compliance Officer | | | |
| DPO (Data Protection Officer) | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 1 month>
**Classification**: CONFIDENTIAL
