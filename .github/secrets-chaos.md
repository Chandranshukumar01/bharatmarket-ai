# GitHub Secrets for Chaos Testing

This document describes the GitHub secrets and environment variables required for chaos testing in CI/CD.

## Required Secrets

### Environment Variables for Chaos Tests

| Secret | Purpose | Example Value | Required |
|--------|---------|---------------|----------|
| `CHAOS_API_URL` | Base URL for chaos test API | `http://localhost:8001` | Yes |
| `DATABASE_URL` | PostgreSQL connection for test DB | `postgresql://user:pass@localhost:5433/bharatmarket_chaos` | Yes |
| `REDIS_URL` | Redis connection for test cache | `redis://localhost:6380/0` | Yes |

### Optional Secrets

| Secret | Purpose | Example Value | Required |
|--------|---------|---------------|----------|
| `RUN_CHAOS_TESTS` | Flag to enable chaos test execution | `1` or `true` | No (defaults to true in CI) |
| `GOOGLE_API_KEY` | For testing AI features under chaos | `AIza...` | No |
| `CLERK_SECRET_KEY` | For auth testing under chaos | `sk_test_...` | No |

## Setting Up Secrets

1. Go to your GitHub repository: `Settings → Secrets and variables → Actions`
2. Click `New repository secret`
3. Add each secret from the table above

## Local Development

For local chaos testing, create a `.env.chaos` file:

```bash
# .env.chaos
CHAOS_API_URL=http://localhost:8001
DATABASE_URL=postgresql://postgres:postgres@localhost:5433/bharatmarket_chaos
REDIS_URL=redis://localhost:6380/0
RUN_CHAOS_TESTS=1
```

Then run chaos tests locally:

```bash
# Start chaos environment
cd tests/chaos
docker-compose -f docker-compose.chaos.yml up -d

# Run chaos tests
pytest tests/chaos/ -v -m chaos --timeout=120
```

## Docker Compose for Chaos

The chaos tests use a separate Docker Compose configuration:

```yaml
# tests/chaos/docker-compose.chaos.yml
services:
  api:
    ports:
      - "8001:8000"  # Chaos test API on port 8001
  postgres:
    ports:
      - "5433:5432"  # Test DB on port 5433
  redis:
    ports:
      - "6380:6379"  # Test cache on port 6380
  toxiproxy:
    ports:
      - "8474:8474"  # Network fault injection
```

## CI/CD Configuration

The chaos workflow (`.github/workflows/chaos.yml`) automatically:

1. Spins up chaos infrastructure via Docker Compose
2. Waits for services to be healthy (`/health/ready`)
3. Runs chaos tests with `pytest -m chaos`
4. Uploads test results as artifacts
5. Posts PR comments with results
6. Fails if >10% of tests fail (allows some flakiness)

## Weekly Schedule

Chaos tests run automatically:
- **When:** Every Sunday at 2:00 AM UTC
- **Where:** GitHub Actions (ubuntu-latest)
- **Trigger:** Also runs on push to main when chaos tests change

## Troubleshooting

### Tests timing out?
Increase timeout in pytest command:
```yaml
pytest tests/chaos/ -v -m chaos --timeout=300
```

### Database connection failures?
Check that test DB is ready before tests:
```bash
docker-compose -f tests/chaos/docker-compose.chaos.yml exec postgres pg_isready
```

### Need to skip chaos tests in CI?
Set `RUN_CHAOS_TESTS=false` in your environment.
