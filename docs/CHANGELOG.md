# Changelog

All notable changes to BharatMarket AI.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.0.1] - 2026-03-23

### Fixed

- **Hardened AsyncSingleflight Primitive** (`backend/utils/async_singleflight.py`)
  - Implemented generation-aware coalescing to remove time-dependence.
  - Added 5ms post-completion grace window for high-speed burst stability.
  - Migrated to `anyio` symmetric yields and monotonic timing.
  - Resolved `assert 2 == 1` race condition under industrial load.
  - Achieved 13/13 pass in definitive coverage suite.

---

## [1.0.0] - 2026-03-16

### Added

- **Campaign Generation API** (`POST /api/v1/campaigns/generate`)
  - AI-powered campaign generation with LangGraph workflow
  - Multi-language support (Hindi, English, Gujarati, Tamil)
  - Multi-channel templates (WhatsApp, SMS)
  - Cultural validation scoring
  - Expected ROI prediction

- **Streaming Campaign Generation** (`POST /api/v1/campaigns/generate/stream`)
  - Server-Sent Events (SSE) for real-time progress updates
  - Parallel language generation
  - Progress tracking for frontend integration

- **Festival Prediction API** (`POST /api/v1/predictions/festival`)
  - TimeGPT + ensemble model forecasting
  - Historical sales uplift prediction
  - Batch prediction for multiple cities
  - Upcoming festival listings by city

- **Customer Segmentation** (`POST /api/v1/segments/customers`)
  - K-Means RFM clustering (Recency, Frequency, Monetary)
  - Sub-10ms inference time
  - Segment distribution analytics
  - Champions, Loyal, Potential, At Risk, Lost categories

- **Analytics Dashboard**
  - Overview metrics endpoint (`GET /api/v1/analytics/metrics/overview`)
  - Campaign performance tracking
  - Cultural safety scores
  - Prediction accuracy metrics

- **Attribution Tracking** (Neo4j)
  - Multi-touch campaign attribution
  - Customer journey visualization
  - Touchpoint recording
  - Graph-based relationship analysis

- **Semantic Search** (ChromaDB)
  - Vector-based campaign search
  - Content similarity matching
  - Filtered search by city, festival, language

- **Authentication & Security**
  - Clerk JWT authentication
  - API key authentication
  - Rate limiting (Redis-based)
  - CORS configuration
  - Security headers middleware

- **Frontend Application**
  - Next.js 16 + React 19
  - Tailwind CSS styling
  - Clerk authentication integration
  - Recharts for analytics visualization
  - Zustand state management

- **Documentation**
  - Complete API reference
  - Quick start guide
  - Architecture documentation
  - Contributing guidelines
  - Deployment guide
  - Troubleshooting guide

### Infrastructure

- Docker containerization
- Docker Compose local development
- Render deployment configuration
- Vercel frontend deployment
- GitHub Actions CI/CD pipeline
- Prometheus metrics instrumentation
- GlitchTip error tracking integration

### Security

- Bandit security scanning
- Dependency vulnerability checking (Trivy)
- Secrets scanning (detect-secrets)
- SQL injection protection (SQLAlchemy ORM)
- XSS protection (automatic escaping)
- CSRF protection

---

## [0.9.0] - 2026-02-20

### Added

- **K-Means Segmentation Implementation** (ADR 001)
  - Customer segmentation with 7 engineered features
  - RFM + City Tier + Region + Festival engagement
  - k=5 clusters: Champions, Loyal, Potential, At Risk, Lost
  - Monthly retraining pipeline
  - 10ms inference target achieved

### Technical Decisions

- Selected K-Means over DBSCAN and HDBSCAN for performance
- 90% business owner comprehension in user testing
- 45ms P95 campaign generation latency

---

## [0.8.0] - 2026-02-15

### Added

- Neo4j graph database integration
- Campaign attribution node recording
- GraphRAG for cultural context

### Changed

- Consolidated database schema from 21 to 17 tables
- Merged lookup tables into JSONB columns
- Optimized with composite indexes for geography queries

---

## [0.7.0] - 2026-02-01

### Added

- TimeGPT integration for festival forecasting
- Ensemble models (XGBoost, LightGBM, CatBoost)
- Historical series support
- Batch prediction endpoint

### Infrastructure

- Redis caching layer
- FastAPI Cache decorator
- TTL strategy: 1 hour for campaigns, 24 hours for segments

---

## [0.6.0] - 2026-01-20

### Added

- WhatsApp Business API integration
- SMS gateway support
- Email notification service
- Webhook registration and triggering

---

## [0.5.0] - 2026-01-10

### Added

- Multi-language campaign generation
- Google Translate API integration
- Cultural validation framework
- Language appropriateness checks

---

## [0.4.0] - 2025-12-15

### Added

- Clerk authentication integration
- JWT token validation middleware
- Protected API routes
- User session management

---

## [0.3.0] - 2025-12-01

### Added

- PostgreSQL database setup
- SQLAlchemy models
- Alembic migrations
- Basic CRUD operations

---

## [0.2.0] - 2025-11-15

### Added

- FastAPI application structure
- Basic campaign generation endpoint
- Template engine
- Festival data integration

---

## [0.1.0] - 2025-11-01

### Added

- Project initialization
- Next.js frontend setup
- Docker configuration
- Basic documentation structure

---

## Migration Guides

### Upgrading to 1.0.0

**Breaking Changes:**

- API endpoint paths changed from `/api/campaigns` to `/api/v1/campaigns`
- Authentication now requires explicit API key or Clerk JWT
- Environment variable names standardized (see DEPLOYMENT.md)

**Migration Steps:**

1. Update API calls to use `/api/v1/` prefix
2. Add authentication headers to all requests
3. Update environment variables:
   ```bash
   # Old
   API_KEY=xxx
   
   # New
   X_API_KEY=xxx
   # or
   CLERK_SECRET_KEY=sk_xxx
   ```

4. Run database migrations:
   ```bash
   alembic upgrade head
   ```

---

## Deprecation Notice

### Deprecated in 1.0.0

- **Streamlit frontend** — Removed in favor of Next.js
  - Timeline: Immediate removal
  - Migration: Use Next.js frontend or API directly

- **Legacy campaign endpoint** (`POST /api/campaigns`)
  - Timeline: Deprecated, will be removed in 2.0.0
  - Migration: Use `POST /api/v1/campaigns/generate`

---

## Security Updates

### 2026-03-16

- Fixed: Dependency vulnerabilities (updated requirements)
- Fixed: Bandit warnings in random number generation
- Added: Security headers middleware
- Added: CORS origin restrictions

### 2026-02-20

- Fixed: SQL injection potential in raw queries
- Added: Input validation on all API endpoints
- Added: Rate limiting protection

---

## Performance Improvements

### 2026-03-16

- Campaign generation: 45ms P99 (was 120ms)
- Segment inference: 10ms (was 50ms)
- Cache hit rate: 85% average
- Startup time: 3 seconds (was 8 seconds)

### 2026-02-20

- Added Redis caching layer
- Implemented async database queries
- Optimized with ORJSON for serialization
- Connection pooling for PostgreSQL

---

## Documentation History

- **2026-03-16**: Complete documentation rewrite (Quick Start, API Reference, Architecture, Contributing, Deployment, Troubleshooting)
- **2026-02-20**: ADR 001: K-Means Segmentation Decision
- **2026-02-15**: ADR 002: Neo4j Attribution
- **2026-02-01**: ADR 003: Free Tier Transparency
- **2026-01-20**: Initial architecture documentation

---

## Future Roadmap

See [ROADMAP.md](ROADMAP.md) for upcoming features:

- Multi-tenant SaaS support
- Advanced analytics dashboard
- WhatsApp Business API enhancements
- Additional Indian languages
- Mobile application

---

## Version Numbering

BharatMarket AI follows [Semantic Versioning](https://semver.org/):

- **MAJOR**: Breaking API changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes (backward compatible)

---

## Contributing to Changelog

When making changes:

1. Add entry under `## [Unreleased]` section
2. Categorize: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`
3. Include issue/PR reference if applicable
4. Move to version section on release

Example:
```markdown
### Added
- New feature description ([#123](https://github.com/.../123))
```
