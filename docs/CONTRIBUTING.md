# BharatMarket AI - Contributing Guide

## Purpose
Guide for developers to set up local development environment, run tests, and troubleshoot common issues.

---

## 🚀 Local Development Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git
- Docker Desktop (optional but recommended)

### 1. Clone and Setup

```bash
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai
```

### 2. Backend Setup

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Optional stacks
pip install -r requirements/extras.txt  # Vector DBs, observability
pip install -r requirements/ml.txt      # ML stack
pip install -r requirements/dev.txt     # Development tools

# Configure environment
copy .env.example .env
# Edit .env with your keys (see Environment Setup below)
```

### 3. Frontend Setup

```bash
cd frontend/next-app
npm install
copy .env.local.example .env.local
# Edit .env.local with Clerk keys and API URL
cd ../..
```

### 4. Run Services

#### Option A: Local Development
```bash
# Terminal 1: Backend
python -m uvicorn backend.api.main:app --reload

# Terminal 2: Frontend
cd frontend/next-app
npm run dev
```

#### Option B: Docker (Recommended)
```bash
# Start core services
docker-compose up -d

# Start with monitoring extras
docker-compose --profile extras up -d

# Check services
docker-compose ps
```

Access points:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Metrics: http://localhost:8000/metrics

---

## ⚙️ Environment Setup

### Required Environment Variables

Create `.env` file:
```bash
# Database (Supabase)
DATABASE_URL=postgresql://postgres.xxxx:[PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres

# Authentication (Clerk)
CLERK_SECRET_KEY=sk_test_...
CLERK_FRONTEND_API=sweet-aardvark-1.clerk.accounts.dev

# Optional API Keys
GOOGLE_API_KEY=your_google_api_key  # For Gemini LLM
TIMEGPT_API_KEY=your_timegpt_key   # For forecasting
```

Create `frontend/next-app/.env.local`:
```bash
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

### Getting API Keys

1. **Clerk Authentication**
   - Sign up at [clerk.com](https://clerk.com)
   - Create new application
   - Copy Publishable Key and Secret Key

2. **Supabase Database**
   - Create project at [database.new](https://database.new)
   - Run SQL scripts from DEPLOYMENT.md
   - Copy Connection URI

3. **Google AI Studio** (Optional)
   - Get API key at [aistudio.google.com](https://aistudio.google.com)
   - Enables Gemini LLM generation

---

## 🧪 Testing

### Run Tests
```bash
# Quick test run
pytest -q

# Detailed test run with coverage
pytest --cov=backend --cov-report=html

# Run specific test file
pytest tests/test_smoke.py -v
```

### Test Categories
- `test_smoke.py` - Basic API functionality
- `test_auth_middleware.py` - Authentication tests
- `test_guards.py` - Rate limiting and validation
- `test_evaluation.py` - Campaign evaluation
- `test_integration_campaigns.py` - End-to-end tests

### Health Checks
```bash
# Basic health
curl http://localhost:8000/health

# API root
curl http://localhost:8000/

# Metrics
curl http://localhost:8000/metrics
```

---

## 🔧 Development Workflow

### Code Quality Tools
```bash
# Linting
ruff check backend/

# Type checking
mypy backend/

# Security scan
bandit -r backend/
```

### Git Workflow
```bash
# Create feature branch
git checkout -b feature/your-feature-name

# Make changes and test
pytest -q

# Commit and push
git add .
git commit -m "feat: add your feature"
git push origin feature/your-feature-name
```

### Pre-commit Checklist
- [ ] Tests pass: `pytest -q`
- [ ] Linting clean: `ruff check backend/`
- [ ] Security scan clean: `bandit -r backend/`
- [ ] Documentation updated (if needed)

---

## 📚 API Testing Examples

### Campaign Generation
```bash
curl -X POST http://localhost:8000/api/v1/campaigns/generate \
  -H "Content-Type: application/json" \
  -H "x-api-key: local_admin_key" \
  -d '{
    "city": "jaipur",
    "festival": "diwali",
    "business_type": "jewelry",
    "budget": 50000,
    "language": "hindi"
  }'
```

### Festival Prediction
```bash
curl -X POST http://localhost:8000/api/v1/predictions/festival \
  -H "Content-Type: application/json" \
  -H "x-api-key: local_admin_key" \
  -d '{
    "city": "jaipur",
    "festival": "diwali",
    "business_type": "jewelry",
    "historical_avg_daily_sales": 10000
  }'
```

### Cultural Validation
```bash
curl -X POST http://localhost:8000/api/v1/campaigns/validate-cultural \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Diwali special! 20% off on gold jewelry",
    "city": "jaipur",
    "festival": "diwali",
    "language": "english"
  }'
```

---

## 🚨 Troubleshooting

### Quick Triage Checklist
1. Check `/health` endpoint
2. Check browser console for frontend errors
3. Check backend logs: `docker-compose logs -f backend`
4. Verify `.env` configuration
5. Test with curl to isolate UI issues

### Common Issues

#### 1. Pydantic v2 Deprecation Warnings
**Symptoms**: Logs show warnings about class-based Config
**Fix**: Safe to ignore for now. Future refactor needed.

#### 2. Database Connection Failed
**Symptoms**: `/health` shows postgres error
**Fix**: 
- Verify `DATABASE_URL` starts with `postgresql://`
- Ensure Postgres/Supabase is running
- Install `asyncpg`: `pip install asyncpg`

#### 3. CORS Errors
**Symptoms**: Browser shows CORS blocked
**Fix**: Add frontend URL to `CORS_ORIGINS` in `.env`

#### 4. Authentication Failed
**Symptoms**: 401 Unauthorized errors
**Fix**: 
- Verify Clerk keys in both frontend and backend
- Use `x-api-key: local_admin_key` for local testing

#### 5. ModuleNotFoundError
**Symptoms**: Missing optional dependencies
**Fix**: Install missing package or appropriate requirements file

#### 6. LLM Generation Returns Mock Text
**Symptoms**: Campaigns return short mock text
**Fix**: Add `GOOGLE_API_KEY` to `.env`

#### 7. LangGraph Checkpointing Errors
**Symptoms**: PostgresSaver unavailable warnings
**Fix**: Set `LANGGRAPH_CHECKPOINTER=memory` or configure Postgres URL

#### 8. TimeGPT Not Used
**Symptoms**: Predictions show `model_used: rule_based_yaml`
**Fix**: Add `TIMEGPT_API_KEY` and install `nixtla`

#### 9. Chroma/Vector Issues
**Symptoms**: No similar campaigns returned
**Fix**: Install `sentence-transformers chromadb` and seed index

#### 10. Docker Issues
**Symptoms**: Services won't start
**Fix**: 
- Check Docker Desktop is running
- Verify ports not in use
- Clear volumes: `docker-compose down -v`

### Error Codes Reference

| Code | Meaning | Fix |
|------|---------|-----|
| 400 | Bad Request | Check input validation against YAML configs |
| 401 | Unauthorized | Add API key or fix Clerk authentication |
| 413 | Payload Too Large | Increase `MAX_REQUEST_BODY_BYTES` |
| 422 | Validation Error | Check city/festival/business_type values |
| 429 | Rate Limited | Increase rate limits or wait |
| 500 | Internal Error | Check logs for LLM or database issues |

---

## 📋 Quick Reference

### Essential Commands
```bash
# Development
pytest -q                          # Run tests
python -m uvicorn backend.api.main:app --reload  # Start backend
npm run dev                        # Start frontend
docker-compose up -d               # Start all services

# Debugging
curl http://localhost:8000/health  # Check service health
docker-compose logs -f backend     # View backend logs
docker-compose ps                  # Check service status

# Quality
ruff check backend/                # Lint code
bandit -r backend/                 # Security scan
mypy backend/                      # Type checking
```

### File Locations
- Backend entry: `backend/api/main.py`
- LangGraph workflow: `backend/models/langgraph_workflow.py`
- Config files: `config/cities.yaml`, `config/festivals.yaml`
- Test suite: `tests/`
- Docker config: `docker-compose.yml`

### Environment Variables Priority
1. `.env` (local development)
2. Docker environment
3. Platform secrets (Render/Vercel)
4. Code defaults

---

## 🤝 Contributing Guidelines

### Before Contributing
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Ensure all tests pass
6. Submit a pull request

### Code Standards
- Follow PEP 8 for Python code
- Use descriptive variable names
- Add docstrings for new functions
- Keep functions small and focused
- Update documentation for API changes

### What to Contribute
- Bug fixes
- New features (with tests)
- Documentation improvements
- Performance optimizations
- Security enhancements

---

## 🏷️ Good First Issues

Looking for ways to contribute? Here are some beginner-friendly tasks:

### 🟢 Easy (1-2 hours)
- **Add more cities**: Expand `config/cities.yaml` with new Indian cities
- **Improve error messages**: Make API errors more user-friendly
- **Add unit tests**: Write tests for uncovered functions
- **Documentation fixes**: Typos, grammar, clarity improvements

### 🟡 Medium (4-8 hours)
- **New festival support**: Add festivals to `config/festivals.yaml`
- **UI enhancements**: Improve the frontend user experience
- **Performance monitoring**: Add more metrics and alerts
- **Mobile responsiveness**: Fix mobile layout issues

### 🔴 Advanced (16+ hours)
- **Multi-language support**: Add translations for new languages
- **A/B testing framework**: Implement campaign A/B testing
- **Advanced analytics**: Build comprehensive analytics dashboard
- **Integration testing**: Add end-to-end test coverage

**How to claim an issue:**
1. Check existing [GitHub Issues](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
2. Comment "I'd like to work on this" 
3. Create a draft PR with your approach
4. Ask for feedback before completing

---

## 📞 Getting Help

For development issues:
1. Check this troubleshooting guide
2. Review existing GitHub issues
3. Check service health endpoints
4. Collect error details and logs
5. Create new issue with full context

---

**Last Updated**: February 7, 2026  
**Maintainers**: Chandranshu Kumar
