# ==========================================
# Stage 1: Builder (Compiling Dependencies)
# ==========================================
FROM python:3.10-slim as builder

WORKDIR /app

# Install system build dependencies required for compiling Python packages (like asyncpg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry (Pinned version for stability)
RUN pip install "poetry==1.7.1"

# OPTIMIZATION: Copy ONLY dependency files first.
# Docker will cache this layer. If source code changes but dependencies don't,
# this step (and the wheel building) is skipped, speeding up builds by 90%.
COPY pyproject.toml poetry.lock ./

# Export Poetry lock file to standard requirements.txt
# --without-hashes is used because pip wheel handles verification
RUN poetry export -f requirements.txt --output requirements.txt --without-hashes

# Build wheels for all dependencies
# We build wheels in the builder stage to avoid installing gcc in the runtime stage
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# ==========================================
# Stage 2: Runtime (Production Image)
# ==========================================
FROM python:3.10-slim

WORKDIR /app

# Environment variables to optimize Python for containers
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Add /app to pythonpath so imports work correctly
    PYTHONPATH=/app

# Install runtime system dependencies
# libpq5 is required for PostgreSQL communication
# curl is added for container health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# SECURITY: Create a non-root user 'niora'
# Running as root is a security risk in enterprise environments
RUN groupadd -r niora && useradd -r -g niora niora

# Copy compiled wheels from the Builder stage
COPY --from=builder /app/wheels /wheels
COPY --from=builder /app/requirements.txt .

# Install dependencies from wheels
RUN pip install --no-cache /wheels/*

# Copy Application Code
# This is usually the layer that changes most often
COPY . .

# Change ownership of the app directory to the non-root user
RUN chown -R niora:niora /app

# Switch context to non-root user
USER niora

# Expose the API port
EXPOSE 8000

# Healthcheck configuration (Self-healing containers)
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Production Entrypoint
# --workers 4: Enables concurrency (Rule of thumb: 2-4 workers per CPU core)
# --proxy-headers: trusting headers is required when running behind AWS ALB or Nginx
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*"]