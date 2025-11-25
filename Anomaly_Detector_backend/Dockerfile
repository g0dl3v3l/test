# Stage 1: Install dependencies
FROM python:3.11-slim-bullseye AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend/AnomalyzerAPI

# Install system dependencies for scientific libraries
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        libopenblas-dev \
        libpq-dev \
        git \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements first for better caching
COPY requirements.txt .

# Remove dev dependencies from requirements.txt before install (see below)
RUN pip install --no-cache-dir -r requirements.txt

# Copy only necessary source code (use .dockerignore to exclude tests, .git, etc.)
COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]