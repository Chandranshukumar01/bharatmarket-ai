# Troubleshooting Guide

Common errors, their causes, and how to fix them.

---

## Campaign Generation Errors

### Error: "Failed to generate campaign for any language"

**Symptom:** API returns 500 with message "Failed to generate campaign for any language"

**Likely causes:**
1. Google API Key missing or invalid
2. AI service rate limit exceeded
3. Network connectivity issues

**Diagnosis:**

```bash
# Check API key is set
echo $GOOGLE_API_KEY

# Test Google API directly
curl "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key=$GOOGLE_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"contents":[{"parts":[{"text":"Hello"}]}]}'
```

**Resolution:**

If API key missing:
```bash
# Add to .env
export GOOGLE_API_KEY="your_actual_key_here"
```

If rate limited:
- Wait 60 seconds and retry
- Check Google Cloud Console quota settings
- Upgrade API tier if consistently hitting limits

---

### Error: "Budget must be positive"

**Symptom:** HTTP 400 with "Budget must be positive"

**Resolution:**

Ensure budget is a positive number:
```json
{
  "budget": 25000,  // Not 0, not negative
  ...
}
```

---

### Error: "Invalid city/festival/business_type"

**Symptom:** HTTP 400 with validation error

**Valid options:**
- **Cities:** jaipur, lucknow, surat, ahmedabad, chennai, delhi, mumbai
- **Business types:** jewelry, textiles, electronics, handicrafts, saree, sweets
- **Festivals:** diwali_2024, dhanteras_2024, holi_2024, eid_2024, etc.

**Resolution:**

Use valid enum values:
```json
{
  "city": "jaipur",
  "business_type": "jewelry",
  "festival": "dhanteras_2024"
}
```

---

## Authentication Errors

### Error: "Authentication failed" (401)

**Symptom:** API returns 401 Unauthorized

**Likely causes:**
1. Missing API key
2. Invalid API key
3. Expired Clerk token

**Diagnosis:**

```bash
# Check if key is being sent
curl -v https://api.bharatmarket.ai/v1/campaigns/generate \
  -H "X-API-Key: YOUR_KEY_HERE"

# Check key format (should start with sk_ or pk_ for Clerk)
echo $CLERK_SECRET_KEY
```

**Resolution:**

For API Key auth:
```python
headers = {
    "X-API-Key": "your_api_key_here"
}
```

For Clerk JWT:
```python
headers = {
    "Authorization": "Bearer YOUR_CLERK_JWT_TOKEN"
}
```

---

## Database Errors

### Error: "Database connection failed"

**Symptom:** Server logs show PostgreSQL connection errors

**Likely causes:**
1. Wrong DATABASE_URL format
2. PostgreSQL not running
3. Firewall blocking connection

**Diagnosis:**

```bash
# Test connection
psql $DATABASE_URL -c "SELECT 1"

# Check URL format
echo $DATABASE_URL
# Should be: postgresql://user:pass@host:port/database
```

**Resolution:**

```bash
# Local development - start PostgreSQL
docker run -d \
  -e POSTGRES_USER=user \
  -e POSTGRES_PASSWORD=pass \
  -e POSTGRES_DB=bharatmarket \
  -p 5432:5432 \
  postgres:15

# Update .env
DATABASE_URL=postgresql://user:pass@localhost:5432/bharatmarket
```

---

### Error: "relation does not exist"

**Symptom:** SQL errors about missing tables

**Resolution:**

Run migrations:
```bash
alembic upgrade head
```

If migrations fail:
```bash
# Reset database (DEVELOPMENT ONLY)
dropdb bharatmarket
createdb bharatmarket
alembic upgrade head
```

---

## Redis Errors

### Error: "Redis connection failed"

**Symptom:** Cache errors, rate limiting not working

**Resolution:**

```bash
# Start Redis locally
docker run -d -p 6379:6379 redis:7

# Or use memory fallback (slower)
# System works without Redis, just no caching
```

---

## Rate Limiting (429 Errors)

### Error: "Too Many Requests"

**Symptom:** HTTP 429 with rate limit headers

**Resolution:**

```python
import time

# Check rate limit headers
response = requests.post(...)
if response.status_code == 429:
    retry_after = int(response.headers.get('Retry-After', 60))
    time.sleep(retry_after)
    response = requests.post(...)  # Retry
```

Rate limits:
- Free tier: 60 requests/minute
- Pro tier: 300 requests/minute

---

## Docker Errors

### Error: "port already allocated"

**Symptom:** Docker can't start because port 8000 is in use

**Resolution:**

```bash
# Find and kill process
lsof -i :8000
kill -9 <PID>

# Or use different port
docker run -p 8001:8000 bharatmarket-api
```

---

### Error: "Cannot connect to Docker daemon"

**Symptom:** Docker commands fail

**Resolution:**

```bash
# Linux - start Docker service
sudo systemctl start docker

# Mac/Windows - restart Docker Desktop
```

---

## Frontend Errors

### Error: "Failed to compile"

**Symptom:** Next.js build fails

**Likely causes:**
1. Missing dependencies
2. TypeScript errors
3. Missing environment variables

**Resolution:**

```bash
cd frontend/next-app

# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install

# Check types
npm run type-check

# Check for missing env vars
cat .env.local
# Must have NEXT_PUBLIC_API_URL and NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY
```

---

### Error: "API route not found" (404)

**Symptom:** Frontend can't reach backend

**Diagnosis:**

```bash
# Check API URL is correct
echo $NEXT_PUBLIC_API_URL
# Should be: http://localhost:8000/api/v1 (local) or full production URL

# Test backend is running
curl $NEXT_PUBLIC_API_URL/health/ready
```

**Resolution:**

Update `.env.local`:
```bash
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

---

## Deployment Errors

### Error: "Build failed" (Render)

**Symptom:** Render deployment fails

**Diagnosis:**

View logs in Render Dashboard → Service → Logs

**Common fixes:**

```bash
# Check requirements/prod.txt exists and is valid
cat requirements/prod.txt

# Check Python version (must be 3.12+)
python --version

# Verify start command
# Should be: uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT
```

---

### Error: "Health check failed"

**Symptom:** Render shows service unhealthy

**Resolution:**

1. Check `/health/ready` endpoint works:
   ```bash
   curl https://your-api.onrender.com/health/ready
   ```

2. Verify environment variables are set in Render dashboard

3. Check database connection string is correct

---

## AI/ML Errors

### Error: "TimeGPT API key missing"

**Symptom:** Festival predictions fail

**Resolution:**

TimeGPT is optional. To disable:
```bash
ENABLE_TIMEGPT=false
```

To enable, get API key from [Nixtla](https://nixtla.io/) and set:
```bash
TIMEGPT_API_KEY=your_key_here
```

---

### Error: "ChromaDB connection failed"

**Symptom:** Semantic search doesn't work

**Resolution:**

Vector search is optional. System works without it.

To enable, start ChromaDB:
```bash
docker run -d -p 8000:8000 chromadb/chroma
```

---

## Common Setup Issues

### Python version mismatch

**Symptom:** Syntax errors, import errors

**Resolution:**

```bash
# Check version
python --version  # Must be 3.12+

# Use pyenv to manage versions
pyenv install 3.12.0
pyenv local 3.12.0
```

---

### ImportError: No module named 'backend'

**Symptom:** Can't import backend modules

**Resolution:**

```bash
# Run from project root
cd /path/to/bharatmarket-ai

# Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Or run with python -m
python -m pytest tests/
```

---

### ModuleNotFoundError in tests

**Symptom:** Tests fail with import errors

**Resolution:**

```bash
# Install test dependencies
pip install -r requirements/test.txt

# Run from project root
python -m pytest tests/ -v
```

---

## Getting Help

If you're stuck:

1. **Check logs:** Application logs show detailed error messages
   ```bash
   # Docker logs
   docker-compose logs -f backend
   
   # Local logs
   tail -f /var/log/bharatmarket/
   ```

2. **Verify environment:**
   ```bash
   python scripts/health_check.py --skip-security
   ```

3. **Search issues:**
   - [GitHub Issues](https://github.com/Chandranshukumar01/bharatmarket-ai/issues)
   - [GitHub Discussions](https://github.com/Chandranshukumar01/bharatmarket-ai/discussions)

4. **Contact support:**
   - Email: chandranshukumar01@gmail.com
   - Include: error message, environment details, steps to reproduce

---

## Debug Mode

Enable debug logging:

```bash
# Backend
export LOG_LEVEL=DEBUG
uvicorn backend.api.main:app --reload

# Frontend
NEXT_PUBLIC_DEBUG=true
npm run dev
```

---

## Health Check Quick Reference

```bash
# Full system check
bash scripts/health_check.sh

# API only
curl http://localhost:8000/health/ready

# Database
psql $DATABASE_URL -c "SELECT version();"

# Redis
redis-cli -u $REDIS_URL ping

# Frontend build
cd frontend/next-app && npm run build
```
