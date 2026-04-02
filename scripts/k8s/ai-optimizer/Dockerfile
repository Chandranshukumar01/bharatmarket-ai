# BharatMarket AI Optimizer
# Lightweight Python 3.11 container for in-cluster RL optimization

FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Ensure logs flush immediately to Docker / kubectl logs
ENV PYTHONUNBUFFERED=1

# Install minimal dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all core ML optimizer files
COPY *.py ./

# Create data directory for Q-table persistence and reports
RUN mkdir -p /data && chown -R 1000:1000 /data
USER 1000

# Execute the main AI orchestration loop
CMD ["python", "main.py"]
