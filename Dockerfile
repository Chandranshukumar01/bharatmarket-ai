# BharatMarket AI - Production Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
COPY requirements/ ./requirements/

# Cache bust: update this date to force fresh install
ARG CACHE_BUST=2026-02-09-deployment-fix-final

# Install Python dependencies using uv (80x faster)
RUN pip install uv && uv pip install --system --no-cache-dir -r requirements.txt

# Install IndicBART optionally
ARG INSTALL_INDICBART=0
RUN if [ "$INSTALL_INDICBART" = "1" ]; then pip install git+https://github.com/AI4Bharat/IndicBART; fi

# Create a non-root user
RUN useradd -m -u 1000 appuser

# Copy application code
COPY backend/ ./backend/
COPY config/ ./config/
COPY scripts/ ./scripts/

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Run application
CMD uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT:-8000}
