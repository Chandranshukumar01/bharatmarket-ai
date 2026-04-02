# Contributing Guide

How to set up BharatMarket AI for development and contribute to the project.

---

## Prerequisites

- **Python 3.12.10** (must use `py -3.12` on Windows if multiple versions installed)
- **Node.js 18+**
- **PostgreSQL 15+**
- **Redis 7+**
- **Git**

---

## Development Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai
```

### 2. Backend Setup

```bash
# Create virtual environment
python -m venv venv

# Activate (Linux/Mac)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements/dev.txt
```

### 3. Frontend Setup

```bash
cd frontend/next-app
npm install
```

### 4. Environment Configuration

Copy and configure environment variables:

```bash
cp .env.example .env
```

Required variables for development:

```bash
# AI Models
GEMINI_API_KEY=your_gemini_api_key

# Database (optional - falls back to SQLite)
DATABASE_URL=postgresql://user:pass@localhost:5432/bharatmarket
REDIS_URL=redis://localhost:6379/0

# Authentication (optional for backend-only development)
CLERK_SECRET_KEY=sk_test_xxx
CLERK_PUBLISHABLE_KEY=pk_test_xxx
```

### 5. Database Setup

```bash
# Run migrations
alembic upgrade head

# Verify database
curl http://localhost:8000/health/ready
```

---

## Running Locally

### Backend Server

```bash
# Terminal 1: From project root
source venv/bin/activate
uvicorn backend.api.main:app --reload --port 8000
```

API documentation available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Frontend Server

```bash
# Terminal 2: From project root
cd frontend/next-app
npm run dev
```

Frontend available at: http://localhost:3000

---

## Development Workflow

### Branch Strategy

```bash
# Create feature branch
git checkout -b feature/your-feature-name

# Make changes
git add .
git commit -m "feat: add new feature"

# Push to origin
git push origin feature/your-feature-name

# Create Pull Request via GitHub
```

### Code Quality

```bash
# Run linting
ruff check backend/

# Run formatting
ruff format backend/

# Run type checking
mypy backend/ --ignore-missing-imports

# Run tests (Python 3.12 required)
py -3.12 -m pytest tests/ -v --cov=backend

# Run optimized tests (faster startup)
TEST_MODE=true py -3.12 -m pytest tests/
```

### Pre-Push Checklist

Run the pre-commit checks manually before creating PR:

```bash
ruff check backend/ && pytest tests/ -x -q
```

This checks:
- Linting and Formatting (Ruff)
- Test execution and immediate failure reporting

---

## Testing

### Run Tests

```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/api/test_campaign_stream.py -v

# With coverage
pytest tests/ -v --cov=backend --cov-report=term-missing

# Run architecture linting
python scripts/arch-lint.py --scan backend/ --ci-mode

# Generate compliance report
python scripts/arch-reporter.py --format json --output report.json
```

### Writing Tests

```python
# tests/test_new_feature.py
import pytest
from backend.services.my_service import my_function


def test_my_function():
    """Test basic functionality."""
    result = my_function("input")
    assert result == "expected_output"


@pytest.mark.asyncio
async def test_async_function():
    """Test async functionality."""
    result = await async_function()
    assert result is not None
```

### Test Structure

- **1700+ tests** covering unit, integration, architecture, chaos, E2E
- **Test startup:** ~60s (optimized from 421s)
- **Coverage target:** 90%
- **Architecture enforcement:** `arch-lint.py` validates patterns

---

## Code Standards

### Python Style

- **Formatter**: Ruff (replaces Black + isort)
- **Line length**: 100 characters
- **Docstrings**: Google style

```python
"""Module docstring."""

from typing import Dict, List


def process_data(items: List[Dict], threshold: float = 0.5) -> Dict:
    """Process a list of data items.

    Args:
        items: List of data dictionaries.
        threshold: Minimum score threshold (default: 0.5).

    Returns:
        Processed results dictionary.

    Raises:
        ValueError: If items is empty.
    """
    if not items:
        raise ValueError("Items list cannot be empty")

    return {"processed": len(items), "threshold": threshold}
```

### Type Hints

Always use type hints:

```python
from typing import Optional

def fetch_user(user_id: int) -> Optional[User]:
    """Fetch user by ID."""
    return db.query(User).get(user_id)
```

### Error Handling

```python
try:
    result = await risky_operation()
except ValidationError as e:
    # Expected error - return 400
    raise HTTPException(status_code=400, detail=str(e))
except Exception:
    # Unexpected error - log and return 500
    logger.exception("Unexpected error in operation")
    raise HTTPException(status_code=500, detail="Internal error")
```

---

## Project Structure

```
bharatmarket-ai/
├── backend/              # FastAPI application
│   ├── api/             # API routes, middleware
│   │   ├── routes/      # Endpoint definitions
│   │   ├── clerk_auth.py # Authentication
│   │   └── main.py      # App entry point
│   ├── models/          # SQLAlchemy models
│   ├── services/        # Business logic
│   └── ...
├── frontend/
│   └── next-app/        # Next.js frontend
├── tests/               # Test suite
├── migrations/          # Alembic migrations
├── docs/                # Documentation
├── scripts/             # Utility scripts
└── config/              # Configuration
```

---

## Making Changes

### API Changes

1. Update Pydantic models in `backend/api/routes/`
2. Add/Update endpoint in router
3. Write tests in `tests/api/`
4. Update `docs/API_REFERENCE.md`

### Database Changes

1. Modify SQLAlchemy models in `backend/models/`
2. Generate migration:
   ```bash
   alembic revision --autogenerate -m "Add new table"
   ```
3. Review migration file in `migrations/versions/`
4. Apply migration:
   ```bash
   alembic upgrade head
   ```

### Frontend Changes

1. Components go in `frontend/next-app/src/components/`
2. API calls in `frontend/next-app/src/lib/api-client.ts`
3. Run type checking: `npx tsc --noEmit`
4. Run linting: `npm run lint`

---

## Debugging

### Backend Debugging

```python
# Add breakpoint
import pdb; pdb.set_trace()

# Or use VS Code debugger with launch.json
```

### Log Levels

```python
import structlog

logger = structlog.get_logger(__name__)

logger.debug("Detailed info for debugging")
logger.info("General information")
logger.warning("Something unexpected but not an error")
logger.error("An error occurred")
```

### Common Issues

**ImportError: No module named 'backend'**
```bash
# Ensure you're running from project root
# Check PYTHONPATH includes project root
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

**Database connection errors**
```bash
# Verify PostgreSQL is running
docker ps | grep postgres

# Check connection string in .env
cat .env | grep DATABASE_URL
```

---

## Documentation

When adding features, update:

- `docs/API_REFERENCE.md` for API changes
- `docs/QUICK_START.md` for new user-facing features
- `docs/ARCHITECTURE.md` for system changes
- This file (`docs/CONTRIBUTING.md`) for process changes

---

## Release Process

1. Update `CHANGELOG.md`
2. Bump version in `pyproject.toml` and `package.json`
3. Create GitHub release
4. Deploy to staging
5. Run smoke tests
6. Deploy to production

---

## Getting Help

- **Questions**: [GitHub Discussions](https://github.com/Chandranshukumar01/bharatmarket-ai/discussions)
- **Bugs**: [GitHub Issues](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
- **Email**: chandranshukumar01@gmail.com

---

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
