# BharatMarket AI - Production Dockerfile
# Multi-stage build for optimized image size (~180MB vs 1.66GB)

# Stage 1: Builder (compile dependencies)
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy and install production requirements
COPY requirements.txt pyproject.toml README.md ./
COPY apps/ ./apps/
# Install into a specific directory for easier copying
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt orjson gunicorn .

# Stage 2: Production (runtime only)
FROM python:3.12-slim

# Install runtime dependencies (libpq for postgres, wget for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# Copy only installed packages from builder
COPY --from=builder /install /home/appuser/.local

# Set environment
# Ensure the installed packages are in the PATH and can be found by Python
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUSERBASE=/home/appuser/.local \
    PYTHONPATH=/home/appuser/.local/lib/python3.12/site-packages \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PORT=8000 \
    HOME=/tmp

# Copy application code
COPY --chown=appuser:appuser apps/__init__.py ./apps/
COPY --chown=appuser:appuser apps/backend/ ./apps/backend/
COPY --chown=appuser:appuser config/ ./config/
COPY --chown=appuser:appuser scripts/ ./scripts/

# Cleanup bytecode and switch user
RUN find /app -name "*.pyc" -delete && \
    find /app -name "__pycache__" -delete && \
    chown -R appuser:appuser /home/appuser/.local

USER appuser

EXPOSE 8000

# 2026 FIX: Use Gunicorn as process manager with UvicornWorker
#   - 4 workers (matches K8s CPU limit of 1000m = 1 core, with async I/O headroom)
#   - Graceful shutdown support for K8s SIGTERM
#   - Worker recycling via max-requests to prevent memory leaks
HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
  CMD wget --quiet --tries=1 --timeout=5 --spider http://localhost:8000/health/live || exit 1

CMD ["gunicorn", "backend.api.factory:create_app", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-w", "2", \
     "--threads", "1", \
     "--backlog", "2048", \
     "-b", "0.0.0.0:8000", \
     "--timeout", "60", \
     "--graceful-timeout", "30", \
     "--keep-alive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "50", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
