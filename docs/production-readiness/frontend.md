# Frontend Production Readiness Document

## 1. Title, Purpose, Scope

**Title**: BharatMarket AI Frontend Production Readiness Assessment

**Purpose**: This document verifies that the Next.js frontend application meets industrial-grade production standards for deployment to Vercel, serving Indian SME customers with high availability, security, and performance.

**Scope**: 
- Next.js 16 + React 19 + TypeScript frontend (`frontend/next-app/`)
- All user journeys from landing to dashboard
- API integration contracts with FastAPI backend
- Deployment pipeline to Vercel
- Security hardening (CSP, XSS, auth)
- Performance budgets and monitoring

**Operational Use**:
- Pre-deployment readiness review (PRR) checklist
- Incident response reference for frontend issues
- Security audit evidence
- Performance regression tracking

---

## 2. UI/UX Functional Mapping

### 2.1 User Journey Inventory

| Journey | Entry Point | Key Screens | Backend Dependencies | Status |
|---------|-------------|-------------|---------------------|--------|
| **Anonymous Landing** | `/` | Hero, Value Props, CTA | None (static) | ⚠️ Needs E2E test |
| **Authentication** | `/sign-in/*` | Clerk modal flow | `/api/v1/health/ready` | ✅ Implemented |
| **Dashboard Overview** | `/dashboard` | Stats, Charts, Campaigns | `/analytics/metrics/*`, `/history/campaigns` | ✅ Implemented |
| **Campaign Generation** | `/dashboard/campaigns` | Generator Form | `/campaigns/generate` | ✅ Implemented |
| **Campaign History** | `/dashboard/history` | Campaign Table | `/history/campaigns` | ✅ Implemented |
| **Evaluation/Insights** | `/dashboard/evaluation` | Metrics Display | `/evaluation/*` | ✅ Implemented |
| **Attribution Analytics** | `/dashboard/attribution` | Revenue Graphs | `/analytics/attribution/*` | ⚠️ Verify endpoints |
| **PDF Export** | `/dashboard/pdf` | Export Panel | `/pdf/*` | ⚠️ Verify endpoints |
| **Settings/Billing** | `/dashboard/settings` | Free Tier Status | N/A (client-side) | ⚠️ Verify existence |
| **Webhook Management** | `/dashboard/webhooks` | Integration Panel | `/webhooks/*` | ⚠️ Verify endpoints |

### 2.2 Critical User Flows (Must Have E2E Coverage)

```
Flow 1: Signup → Onboarding → First Campaign
1. Landing page CTA click
2. Clerk signup flow
3. Dashboard redirect
4. Campaign generator form submit
5. SSE streaming response
6. Campaign save/display

Flow 2: Dashboard → Analytics → Export
1. Dashboard data load (3+ API calls)
2. Filter application
3. Chart rendering
4. PDF export request
5. Download completion

Flow 3: Authentication Edge Cases
1. Token expiry mid-session
2. Network failure recovery
3. Permission denied handling
```

### 2.3 Browser Support Matrix

| Browser | Minimum Version | Test Priority | Notes |
|---------|----------------|---------------|-------|
| Chrome | 120+ | P0 | Primary development target |
| Firefox | 120+ | P1 | Full feature parity |
| Safari | 17+ | P1 | iOS/macOS enterprise users |
| Edge | 120+ | P2 | Windows enterprise |
| Mobile Chrome | 120+ | P0 | Tier 2/3 India primary |
| Mobile Safari | 17+ | P0 | iOS India market |

**Evidence Required**:
- [ ] BrowserStack or Playwright cross-browser test results
- [ ] Screenshot matrix of key journeys per browser
- [ ] Mobile responsiveness test (Chrome DevTools + real devices)

---

## 3. API Integration Points

### 3.1 Backend Contract Inventory

| Endpoint | Method | Frontend Usage | Response Schema | Version |
|----------|--------|---------------|-----------------|---------|
| `/api/v1/health/ready` | GET | Health check | `{status, dependencies}` | v1 |
| `/api/v1/history/campaigns` | GET | Dashboard load | Paginated campaign list | v1 |
| `/api/v1/analytics/metrics/charts` | GET | Dashboard charts | Chart data object | v1 |
| `/api/v1/campaigns/generate` | POST | Campaign form | Campaign object | v1 |
| `/api/v1/campaigns/generate/stream` | POST | SSE streaming | Event stream | v1 |
| `/api/v1/evaluation/*` | GET/POST | Evaluation page | Metrics/feedback | v1 |
| `/api/v1/analytics/attribution/*` | GET | Attribution charts | Graph data | v1 |
| `/api/v1/pdf/*` | POST | Export feature | Binary PDF | v1 |
| `/api/v1/webhooks/*` | GET/POST/DELETE | Webhook management | Webhook list/config | v1 |

### 3.2 API Versioning Strategy

**Current State**: All endpoints use `/api/v1/` prefix

**Backward Compatibility Guarantee**:
- API version pinned in `src/lib/api-client.ts:186`
- Breaking changes require new major version
- Deprecation notices: 90-day advance warning

**Evidence Required**:
- [ ] API contract tests (Pact or similar)
- [ ] Schema validation tests for all endpoints
- [ ] Breaking change detection in CI

### 3.3 Error Handling Matrix

| HTTP Status | Frontend Behavior | User Message | Retry Logic |
|-------------|------------------|--------------|-------------|
| 200 | Success processing | N/A | None |
| 401 | Clerk re-auth redirect | "Session expired, please sign in again" | Immediate redirect |
| 403 | Permission denied | "You don't have access" | No retry |
| 404 | Data not found | "Resource not found" | No retry |
| 422 | Validation error | Display field errors | No retry |
| 429 | Rate limited | "Too many requests, retrying..." | Exponential backoff |
| 500 | Server error | "Something went wrong, try again" | 3 retries with backoff |
| 503 | Service unavailable | "Service temporarily unavailable" | 3 retries with backoff |

**Evidence Required**:
- [ ] Error boundary test coverage
- [ ] Network failure simulation tests
- [ ] User-facing error message audit

---

## 4. Automated Test Matrix

### 4.1 Unit Tests (Jest/Vitest)

| Component/Hook | Test File | Coverage Target | Current Status |
|----------------|-----------|-----------------|---------------|
| `api-client.ts` | `__tests__/api-client.test.ts` | 90% | ⚠️ Verify exists |
| `useApiClient()` hook | `__tests__/hooks/useApiClient.test.ts` | 85% | ⚠️ Verify exists |
| Analytics aggregator | `__tests__/lib/analytics-aggregator.test.ts` | 80% | ⚠️ Verify exists |
| Filtering engine | `__tests__/lib/filtering-engine.test.ts` | 80% | ⚠️ Verify exists |
| Dashboard shell | `__tests__/components/dashboard-shell.test.tsx` | 75% | ⚠️ Verify exists |
| Campaign generator form | `__tests__/components/campaigns/generator-form.test.tsx` | 80% | ⚠️ Verify exists |

**Test Commands**:
```bash
# Run all unit tests
cd frontend/next-app
npm test

# Run with coverage
npm test -- --coverage

# Watch mode for development
npm test -- --watch
```

**Pass Criteria**:
- All tests pass (`PASS` status)
- Coverage ≥ 80% for critical paths
- No snapshot mismatches (unless intentional update)

### 4.2 Integration Tests

| Integration | Test File | Backend Mock | Validation |
|-------------|-----------|--------------|------------|
| API client + fetch | `__tests__/integration/api-integration.test.ts` | MSW or nock | Request/response cycle |
| Clerk auth flow | `__tests__/integration/auth-flow.test.tsx` | Clerk mock | Token handling, refresh |
| Campaign generation | `__tests__/integration/campaign-flow.test.ts` | SSE mock | Streaming handling |
| Dashboard data load | `__tests__/integration/dashboard-load.test.ts` | API mock | 3+ concurrent calls |

**Evidence Required**:
- [ ] Integration test suite passes in CI
- [ ] Mock server configuration documented
- [ ] Test data fixtures version controlled

### 4.3 End-to-End Tests (Playwright)

| User Journey | Test File | Steps | Expected Duration |
|--------------|-----------|-------|-------------------|
| Complete signup flow | `e2e/signup.spec.ts` | 8 steps | < 30s |
| Create first campaign | `e2e/campaign-create.spec.ts` | 12 steps | < 45s |
| Dashboard analytics | `e2e/dashboard.spec.ts` | 6 steps | < 20s |
| PDF export | `e2e/pdf-export.spec.ts` | 5 steps | < 30s |
| Mobile responsive | `e2e/mobile.spec.ts` | 4 viewports | < 60s |

**Playwright Configuration** (`playwright.config.ts` must exist):
```typescript
export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: [['html'], ['junit', { outputFile: 'results.xml' }]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:3000',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
    { name: 'Mobile Chrome', use: { ...devices['Pixel 5'] } },
    { name: 'Mobile Safari', use: { ...devices['iPhone 12'] } },
  ],
});
```

**Evidence Required**:
- [ ] Playwright test suite passes in CI
- [ ] Test report with screenshots/video
- [ ] Cross-browser test matrix results
- [ ] Mobile viewport test results

---

## 5. Performance Requirements

### 5.1 Core Web Vitals Targets

| Metric | Target | Lighthouse Min | Industry Good | Notes |
|--------|--------|----------------|---------------|-------|
| **LCP** (Largest Contentful Paint) | < 2.5s | 0.95 score | < 2.5s | Hero image priority |
| **INP** (Interaction to Next Paint) | < 200ms | 0.95 score | < 200ms | Button/form response |
| **CLS** (Cumulative Layout Shift) | < 0.1 | 0.95 score | < 0.1 | Layout stability |
| **TTFB** (Time to First Byte) | < 600ms | N/A | < 600ms | Vercel edge function |
| **FCP** (First Contentful Paint) | < 1.8s | N/A | < 1.8s | Initial paint |
| **TTI** (Time to Interactive) | < 3.8s | N/A | < 3.8s | Full interactivity |
| **TBT** (Total Blocking Time) | < 200ms | N/A | < 200ms | Main thread free |

### 5.2 Bundle Size Budgets

| Resource | Budget | Current | Tool |
|----------|--------|---------|------|
| Initial JS | < 200 KB | <ANALYZE> | `@next/bundle-analyzer` |
| Initial CSS | < 50 KB | <ANALYZE> | CSS extraction |
| Total images | < 500 KB | <ANALYZE> | `public/` analysis |
| Recharts (lazy) | < 150 KB (on demand) | <ANALYZE> | Dynamic import |

**Bundle Analysis Command**:
```bash
ANALYZE=true npm run build
# Opens browser with bundle visualization
```

### 5.3 Runtime Performance

| Interaction | p50 Target | p95 Target | p99 Target |
|-------------|-----------|-----------|-----------|
| Dashboard initial load | 1.5s | 2.5s | 4s |
| Campaign form submission | 500ms | 1s | 2s |
| Chart render (Recharts) | 300ms | 600ms | 1s |
| SSE message processing | 50ms | 100ms | 200ms |
| Filter application | 100ms | 300ms | 500ms |

### 5.4 Lighthouse CI Configuration

Current configuration (`lighthouserc.json`):
```json
{
  "ci": {
    "collect": {
      "url": ["http://localhost:3000"],
      "numberOfRuns": 3
    },
    "assert": {
      "assertions": {
        "categories:performance": ["error", {"minScore": 0.9}],
        "categories:accessibility": ["error", {"minScore": 0.95}],
        "categories:best-practices": ["error", {"minScore": 0.95}],
        "categories:seo": ["error", {"minScore": 0.95}]
      }
    }
  }
}
```

**Evidence Required**:
- [ ] Lighthouse CI runs in GitHub Actions
- [ ] Latest scores: Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 95, SEO ≥ 95
- [ ] Performance budget enforcement (bundle size)
- [ ] Core Web Vitals field data (if deployed)

---

## 6. Security Requirements

### 6.1 Content Security Policy (CSP)

Required CSP headers (must be configured in `next.config.ts` or Vercel dashboard):

```typescript
// next.config.ts
const nextConfig: NextConfig = {
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          {
            key: 'Content-Security-Policy',
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-eval' 'unsafe-inline' https://clerk.accounts.dev",
              "style-src 'self' 'unsafe-inline'",
              "img-src 'self' data: https:",
              "font-src 'self'",
              "connect-src 'self' https://api.bharatmarket.ai https://clerk.accounts.dev",
              "frame-src 'self' https://clerk.accounts.dev",
              "object-src 'none'",
              "base-uri 'self'",
              "form-action 'self'",
              "upgrade-insecure-requests",
            ].join('; '),
          },
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin',
          },
          {
            key: 'Permissions-Policy',
            value: 'camera=(), microphone=(), geolocation=(self)',
          },
        ],
      },
    ];
  },
};
```

### 6.2 XSS Mitigation

| Vector | Mitigation | Verification |
|--------|-----------|--------------|
| Stored XSS (campaign content) | Output encoding, React auto-escape | Content audit |
| Reflected XSS (URL params) | URL validation, React Router | Param sanitization |
| DOM XSS (innerHTML) | NEVER use `dangerouslySetInnerHTML` | Code search |
| Template injection | Zod validation on all inputs | Schema tests |

### 6.3 Authentication Security

| Control | Implementation | Evidence |
|---------|---------------|----------|
| JWT validation | Clerk SDK handles JWKS | N/A (handled by Clerk) |
| Token storage | HttpOnly cookie (Clerk) | Network tab inspection |
| Session expiry | Clerk auto-refresh | Session timeout test |
| Logout cleanup | `UserButton` + `signOut()` | State clear verification |
| Route protection | Middleware (`middleware.ts`) | Unauthenticated redirect test |

### 6.4 Dependency Security

```bash
# Run audit (already in npm_audit.txt)
npm audit

# Fix automatically
npm audit fix

# Update deps
npm update

# Outdated check
npm outdated
```

**Evidence Required**:
- [ ] `npm audit` shows 0 critical, 0 high vulnerabilities
- [ ] Dependency update policy documented
- [ ] Snyk or Dependabot integration

---

## 7. Accessibility Conformance

### 7.1 WCAG 2.1 Level AA Requirements

| Principle | Requirements | Verification |
|-----------|-------------|--------------|
| **Perceivable** | Alt text for images, captions, contrast | Axe DevTools scan |
| **Operable** | Keyboard navigation, focus indicators | Tab navigation test |
| **Understandable** | Error prevention, consistent labels | Screen reader test |
| **Robust** | Valid HTML, ARIA landmarks | W3C validator |

### 7.2 Accessibility Test Checklist

- [ ] All images have descriptive `alt` text
- [ ] Form inputs have associated labels
- [ ] Focus order is logical (Tab navigation)
- [ ] Focus indicators visible (2px outline minimum)
- [ ] Color contrast ≥ 4.5:1 for normal text
- [ ] Error messages associated with inputs (`aria-describedby`)
- [ ] Modal dialogs trap focus
- [ ] Skip links for keyboard users
- [ ] Screen reader announces dynamic content changes
- [ ] No reliance on color alone for information

**Testing Tools**:
- Axe DevTools browser extension
- Lighthouse accessibility audit
- NVDA/VoiceOver screen reader manual test
- Keyboard-only navigation test

### 7.3 Target Compliance

**Target**: WCAG 2.1 Level AA (mandatory for Indian government/compliance)
**Audit Frequency**: Quarterly
**Evidence**: Lighthouse accessibility score ≥ 95

---

## 8. Deployment Validation

### 8.1 Vercel Deployment Checklist

| Check | Command/Action | Expected Result |
|-------|---------------|-----------------|
| Build success | `npm run build` | Exit 0, `.next/` created |
| Lint pass | `npm run lint` | No errors |
| Type check | `npx tsc --noEmit` | No TypeScript errors |
| Bundle size | `ANALYZE=true npm run build` | Under budget |
| Environment variables | Vercel dashboard | All `NEXT_PUBLIC_*` set |
| Build logs | Vercel dashboard | No warnings |
| Preview deployment | PR push | Preview URL generated |
| Production deployment | Merge to main | bharatmarket-ai.vercel.app |

### 8.2 Environment Configuration

Required environment variables in Vercel:

| Variable | Value | Secret? |
|----------|-------|---------|
| `NEXT_PUBLIC_API_URL` | `https://api.bharatmarket.ai/api/v1` | No |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | `pk_...` | No |
| `CLERK_SECRET_KEY` | `sk_...` | Yes |
| `NEXT_TELEMETRY_DISABLED` | `1` | No |

### 8.3 Post-Deployment Verification

```bash
# Health check
curl -s https://bharatmarket-ai.vercel.app/api/health | jq .

# Smoke test
curl -s https://bharatmarket-ai.vercel.app | grep -q "BharatMarket AI"

# Core Web Vitals (via PageSpeed Insights)
# https://pagespeed.web.dev/?url=https://bharatmarket-ai.vercel.app
```

### 8.4 Rollback Procedure

| Scenario | Action | Time to Recovery |
|----------|--------|-----------------|
| Critical bug | Vercel dashboard → Rollback | < 2 minutes |
| Failed deployment | Auto-rollback on failed health check | < 1 minute |
| Data corruption | Revert commit + redeploy | < 5 minutes |

---

## 9. Evidence Collection Template

### 9.1 Required Artifacts

| Evidence Type | Location/Command | Acceptable Format |
|--------------|------------------|-------------------|
| Unit test report | `npm test -- --coverage` | HTML, CLI output |
| E2E test video | Playwright report | MP4, GIF |
| Lighthouse scores | `lighthouse-ci` | JSON, HTML |
| Bundle analysis | `ANALYZE=true npm run build` | HTML visualization |
| Security audit | `npm audit` | CLI output |
| Accessibility scan | Axe DevTools | JSON export |
| Build logs | Vercel dashboard | Text export |
| Deployment verification | Smoke test script | CLI output |

### 9.2 Evidence Storage

Store all evidence in:
- `/docs/evidence/frontend/` directory
- Or CI artifacts (GitHub Actions artifacts)
- Link in this document: `<REPORT_LINK>`

---

## 10. Production Readiness Scorecard

| Category | Weight | Score (0-100) | Weighted | Status |
|----------|--------|---------------|----------|--------|
| Functional Completeness | 20% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| Test Coverage | 20% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| Performance | 20% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| Security | 20% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| Accessibility | 10% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| Deployment | 10% | <SCORE> | <WEIGHTED> | ⚠️ Pending |
| **TOTAL** | 100% | **<TOTAL>** | **<WEIGHTED_TOTAL>** | ⚠️ |

**Pass Threshold**: ≥ 85% overall
**Critical Gates**: Test Coverage ≥ 80%, Security = 100%, Performance ≥ 90%

---

## 11. Action Items & Owners

| ID | Action | Owner | Due Date | Status |
|----|--------|-------|----------|--------|
| F-001 | Create Playwright E2E test suite | <OWNER> | <DATE> | 🔴 Not Started |
| F-002 | Achieve 80% unit test coverage | <OWNER> | <DATE> | 🔴 Not Started |
| F-003 | Configure CSP headers | <OWNER> | <DATE> | 🔴 Not Started |
| F-004 | Run Lighthouse CI in GitHub Actions | <OWNER> | <DATE> | 🔴 Not Started |
| F-005 | WCAG 2.1 AA audit | <OWNER> | <DATE> | 🔴 Not Started |
| F-006 | Cross-browser test matrix | <OWNER> | <DATE> | 🔴 Not Started |
| F-007 | Bundle size budget enforcement | <OWNER> | <DATE> | 🔴 Not Started |
| F-008 | Document API contracts | <OWNER> | <DATE> | 🔴 Not Started |

---

## 12. Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Frontend Lead | | | |
| QA Engineer | | | |
| Security Reviewer | | | |
| Product Owner | | | |

**Document Version**: 1.0
**Last Updated**: <DATE>
**Next Review**: <DATE + 3 months>
