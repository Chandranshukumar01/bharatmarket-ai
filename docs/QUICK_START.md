# Quick Start Guide

Get your first campaign generated in 15 minutes.

**Version:** 1.0.3 | **Last Updated:** March 30, 2026

---

## Prerequisites

Before you begin:

- **Python 3.12.10** (Windows users: use `py -3.12` if multiple versions installed)
- **Docker** (optional, for containerized setup)
- A valid **Google API Key** (for Gemini AI models)
- (Optional) **Clerk account** for authentication

---

## Step 1: Clone and Configure

```bash
# Clone the repository
git clone https://github.com/Chandranshukumar01/bharatmarket-ai.git
cd bharatmarket-ai

# Copy environment template
cp .env.example .env
```

Edit `.env` and add your keys:

```bash
# Required
GOOGLE_API_KEY=your_google_api_key_here

# For frontend authentication (optional for API-only usage)
CLERK_SECRET_KEY=sk_test_your_key_here
CLERK_PUBLISHABLE_KEY=pk_test_your_key_here

# Database (uses SQLite default if not set)
DATABASE_URL=postgresql://user:pass@localhost:5432/bharatmarket
REDIS_URL=redis://localhost:6379/0
```

---

## Step 2: Start the Server

### Option A: Docker (Recommended)

```bash
# Start all services
docker-compose up --build -d

# Verify health
curl http://localhost:8000/health/ready
```

### Option B: Local Python (Windows with Python 3.12)

```bash
# Create virtual environment
python -m venv venv

# Activate
venv\Scripts\activate

# Install dependencies
py -3.12 -m pip install -r requirements.txt

# Start server (must use Python 3.12)
py -3.12 -m uvicorn backend.api.main:app --reload --port 8000
```

---

## Step 3: Verify Setup

Test the API is running:

```bash
curl http://localhost:8000/health/ready
```

Expected response:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "services": {
    "database": "connected",
    "redis": "connected"
  }
}
```

---

## Step 4: Generate Your First Campaign

### Using Python

```python
import requests

# API configuration
BASE_URL = "http://localhost:8000/api/v1"
API_KEY = "your_api_key_here"  # If using API key auth

# Campaign request
campaign_request = {
    "city": "jaipur",
    "business_type": "jewelry",
    "festival": "dhanteras_2024",
    "budget": 25000,
    "languages": ["hindi", "english"],
    "channels": ["whatsapp"],
    "tone": "festive"
}

# Make request
response = requests.post(
    f"{BASE_URL}/campaigns/generate",
    json=campaign_request,
    headers={
        "Content-Type": "application/json",
        "X-API-Key": API_KEY  # Optional: omit if no auth required
    }
)

# Handle response
campaign = response.json()

# Print results
print("=== Hindi Campaign ===")
print(campaign["templates"]["whatsapp"]["hindi"])

print("\n=== English Campaign ===")
print(campaign["templates"]["whatsapp"]["english"])

print(f"\nCultural Score: {campaign['cultural_validation']['score']:.2f}")
print(f"Expected ROI: {campaign['expected_roi']['predicted']:.2f}%")
```

### Using cURL

```bash
# Campaign generation request
curl -X POST http://localhost:8000/api/v1/campaigns/generate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_api_key_here" \
  -d '{
    "city": "jaipur",
    "business_type": "jewelry",
    "festival": "dhanteras_2024",
    "budget": 25000,
    "languages": ["hindi", "english"],
    "channels": ["whatsapp"]
  }'
```

---

## Step 5: Predict Festival Sales

Forecast sales uplift for upcoming festivals:

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/predictions/festival",
    json={
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "historical_avg_daily_sales": 50000
    }
)

prediction = response.json()
print(f"Predicted Uplift: {prediction['prediction']['uplift_percent']:.1f}%")
print(f"Confidence: {prediction['confidence']:.2f}")
```

---

## Next Steps

- **[API Reference](API_REFERENCE.md)** — Complete endpoint documentation
- **[Authentication](AUTHENTICATION.md)** — Setting up Clerk auth
- **[Architecture](ARCHITECTURE.md)** — Understanding the system
- **[Contributing](CONTRIBUTING.md)** — Development setup

---

## Troubleshooting

### Server won't start

```bash
# Check Python version
python --version  # Must be 3.12+

# Check port availability
lsof -i :8000  # Kill process if needed: kill -9 <PID>

# View logs
docker-compose logs -f backend
```

### Campaign generation fails

- Verify `GOOGLE_API_KEY` is set and valid
- Check network connectivity to Google's API
- Review server logs for specific errors

### Database connection errors

The system falls back to SQLite if PostgreSQL is not configured. For production, set `DATABASE_URL` with valid PostgreSQL credentials.

---

## Need Help?

- [GitHub Issues](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
- [Troubleshooting Guide](TROUBLESHOOTING.md)
