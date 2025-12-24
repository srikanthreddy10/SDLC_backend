# syntax=docker/dockerfile:1.4
# Build stage - compile dependencies with uv
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies with cache busting
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Install uv package manager
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir uv

# Copy requirements (layer caching)
COPY requirements.txt .

# Create virtual environment and install dependencies using uv
RUN uv venv /build/venv && \
    uv pip install --no-cache-dir -r requirements.txt --python /build/venv/bin/python

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies only
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder
COPY --from=builder --chown=1001:1001 /build/venv /app/venv

# Set environment variables
ENV PATH="/app/venv/bin:$PATH" \
    VIRTUAL_ENV="/app/venv" \
    PYTHONUNBUFFERED=1 \
    UV_NO_COMPILE=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy backend code
COPY --chown=1001:1001 . .

# Create non-root user for security
RUN groupadd -r appuser -g 1001 && useradd -r -u 1001 -g appuser appuser

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
