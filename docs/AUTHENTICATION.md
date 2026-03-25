# Authentication & Authorization

BharatMarket AI uses [Clerk](https://clerk.com/) for identity management, user authentication, and tenant isolation, backed by strict backend enforcement and 2026 industrial security standards.

## Setup Requirements

You need a Clerk account and a set of API keys.

1. Create a Clerk application in the dashboard.
2. Get your Publishable Key and Secret Key.
3. Add them to your environment files:

**Backend `.env`:**
```ini
CLERK_SECRET_KEY=sk_test_...
CLERK_PUBLISHABLE_KEY=pk_test_... # Required by frontend if serving HTML
```

**Frontend `.env.local`:**
```ini
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
```

## JWT Verification Flow

The frontend securely manages sessions using Clerk's Next.js SDK. When making API requests to the backend, the frontend attaches a JWT Bearer token in the `Authorization` header.

The backend FastAPI application relies on `backend.api.clerk_auth.py` for token verification:
1. Validates the JWT structure and signature using Clerk's public JWKS.
2. Strict expiry checks ensuring no replay attacks.
3. Public routes are securely bypassed using an exact-match and regex allowlist (e.g., `/health/ready`, `/v1/webhooks/clerk`).

## API Keys (Service-to-Service)

For programmatic access or background tasks, the backend supports `X-API-Key` headers authenticated via `APIKeyMiddleware`.
- API keys are validated using constant-time string comparison (`secrets.compare_digest`) to prevent timing attacks.
- Missing headers result in a clean `401 Unauthorized` fail-closed response.

## Development Mode Bypass

During local development or testing, you can bypass complex auth flows by setting the `TEST_MODE=true` environment variable.
When `TEST_MODE=true`, the `get_current_user` dependency will return a mock user profile instead of demanding a valid Clerk token.
*Note: This bypass is strictly disabled in staging/production deployment profiles to prevent security incidents.*
