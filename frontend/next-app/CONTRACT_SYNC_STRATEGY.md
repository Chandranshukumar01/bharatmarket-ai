# Contract Sync Strategy

## The Problem

> "Outdated mocks lead to false confidence"

Your frontend mocks can drift from your backend implementation, causing:
- Production crashes on schema mismatch
- Silent data corruption
- Failed deployments

## The Solution: Multi-Layer Defense

### Layer 1: Shared Schemas (Zod)
**Status: ✅ IMPLEMENTED**

```typescript
// src/lib/api-contract.ts
export const CampaignGenerationRequestSchema = z.object({
  city: z.string().min(2),
  festival: z.string().min(2),
  // ...
});
```

Used by:
- Frontend API client (validates responses)
- MSW mocks (generates valid data)
- Can be shared with backend (if both TypeScript)

### Layer 2: Strict Validation
**Status: ✅ IMPLEMENTED**

Enable in CI/production:
```bash
NEXT_PUBLIC_STRICT_VALIDATION=true
```

Behavior:
- `safeParse` → `parse` (hard fail)
- Schema mismatch throws error
- Logs detailed mismatch info

### Layer 3: Smoke Tests
**Status: ✅ IMPLEMENTED**

Run against real backend:
```bash
# Test real API
npm run test:smoke:real

# This detects:
# - Endpoint availability
# - Response shape drift
# - Schema mismatches
```

### Layer 4: Hybrid Mode
**Status: ✅ IMPLEMENTED**

Use real API for critical endpoints, mocks for others:
```bash
# Hybrid configuration
NEXT_PUBLIC_HYBRID_CONFIG='{"/analytics": "real", "/campaigns": "mock"}'
```

## Recommended CI/CD Flow

```yaml
# .github/workflows/contract-check.yml
name: Contract Validation

on: [push, pull_request]

jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      # 1. Run tests with mocks
      - name: Test with mocks
        run: npm test
        env:
          NEXT_PUBLIC_API_MODE: mock
      
      # 2. Run smoke tests against staging
      - name: Smoke test real backend
        run: npm run test:smoke:real
        env:
          NEXT_PUBLIC_API_URL: https://staging-api.bharatmarket.ai/api/v1
          NEXT_PUBLIC_STRICT_VALIDATION: true
        continue-on-error: false  # Fail on contract violation
      
      # 3. Verify schema exports
      - name: Check contract exports
        run: npx ts-node scripts/verify-contract.ts
```

## Sync Strategies

### Option A: Shared Package (Recommended for TS backend)

```
packages/
  api-contract/
    src/
      schemas.ts       # Zod schemas
      types.ts         # TypeScript types
    package.json
```

Both frontend and backend import from `api-contract`.

### Option B: OpenAPI Spec

```yaml
# openapi.yaml
openapi: 3.0.0
paths:
  /campaigns/generate:
    post:
      requestBody:
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CampaignRequest'
```

Generate:
- Frontend types from OpenAPI
- Backend validation from OpenAPI
- MSW mocks from OpenAPI

### Option C: Pact (Consumer-Driven Contracts)

```typescript
// Define contract
const pact = new Pact({ consumer: 'frontend', provider: 'backend' });

await pact
  .addInteraction({
    state: 'campaigns exist',
    uponReceiving: 'get campaigns list',
    withRequest: { method: 'GET', path: '/campaigns' },
    willRespondWith: {
      status: 200,
      body: CampaignResultSchema,
    },
  });
```

## Streaming Contract (Critical)

Your app uses Server-Sent Events (SSE). This is where mocks often lie.

### Real Backend Must Support:

```
Content-Type: text/event-stream
Transfer-Encoding: chunked

data: {"language": "hindi", "content": "..."}

data: {"language": "english", "content": "..."}

data: [DONE]
```

### Mock Must Match:

```typescript
// src/mocks/handlers.ts
http.post('/campaigns/generate/stream', async () => {
  const stream = new ReadableStream({
    start(controller) {
      // Must emit valid SSE format
      controller.enqueue('data: {"language": "hindi"}\n\n');
      controller.enqueue('data: [DONE]\n\n');
    }
  });
  
  return new HttpResponse(stream, {
    headers: {
      'Content-Type': 'text/event-stream',
    },
  });
});
```

### Validation:

```bash
# Test streaming behavior
npm run test:smoke:real

# Check for:
# - Correct Content-Type
# - Valid SSE format
# - Proper chunking
```

## Recommended Package.json Scripts

```json
{
  "scripts": {
    "test": "jest",
    "test:e2e": "playwright test",
    "test:smoke:real": "ts-node scripts/smoke-test-real.ts",
    "test:contract": "npm run test:smoke:real",
    "validate:mocks": "ts-node scripts/validate-mocks.ts",
    "dev:mock": "NEXT_PUBLIC_API_MODE=mock next dev",
    "dev:real": "NEXT_PUBLIC_API_MODE=real next dev",
    "dev:hybrid": "NEXT_PUBLIC_HYBRID_CONFIG='{...}' next dev"
  }
}
```

## Warning Signs of Drift

| Symptom | Cause | Fix |
|---------|-------|-----|
| `SCHEMA_MISMATCH` error | Backend changed response | Update `api-contract.ts` |
| Smoke tests fail | Endpoint removed/changed | Update handlers + client |
| Production crash | Mock was "optimistic" | Add strict validation |
| Type errors | Schema out of sync | Regenerate types |

## Current Status

| Component | Status | Notes |
|-----------|--------|-------|
| Zod Schemas | ✅ | Defined in `api-contract.ts` |
| Strict Validation | ✅ | Configurable via env |
| Smoke Tests | ✅ | `scripts/smoke-test-real.ts` |
| Hybrid Mode | ✅ | `HYBRID_CONFIG` exported |
| Shared Package | ❌ | Requires backend changes |
| OpenAPI Spec | ❌ | Future enhancement |
| Pact Tests | ❌ | Future enhancement |

## Next Actions

1. **Run smoke test now:**
   ```bash
   npm run test:smoke:real
   ```

2. **Enable strict validation in CI:**
   ```yaml
   env:
     NEXT_PUBLIC_STRICT_VALIDATION: true
   ```

3. **Document backend contract:**
   - Get backend team to use same Zod schemas
   - Or generate OpenAPI spec from backend

4. **Monitor for drift:**
   - Run smoke tests weekly
   - Alert on schema mismatch
