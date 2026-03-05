# BharatMarket AI - Production Dockerfile
# Multi-stage build for optimized image size (~180MB vs 1.66GB)

# Stage 1: Builder (compile dependencies)
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy and install production requirements only
COPY requirements/base.txt .
RUN pip install --user --no-cache-dir -r base.txt

# Stage 2: Production (runtime only)
FROM python:3.11-slim

# Install runtime dependencies (libpq for postgres, wget for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# Copy only installed packages from builder
COPY --from=builder /root/.local /home/appuser/.local

# Set environment
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PORT=8000

# Copy application code
COPY --chown=appuser:appuser backend/ ./backend/
COPY --chown=appuser:appuser config/ ./config/
COPY --chown=appuser:appuser scripts/ ./scripts/
COPY --chown=appuser:appuser cache/ ./cache/

# Cleanup bytecode and switch user
RUN find /app -name "*.pyc" -delete && \
    find /app -name "__pycache__" -delete && \
    chown -R appuser:appuser /home/appuser/.local

USER appuser

EXPOSE 8000

# Free tier: 1 worker, memory efficient + health check using wget
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD wget --quiet --tries=1 --timeout=5 --spider http://localhost:8000/health || exit 1

CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--loop", "uvloop"]
