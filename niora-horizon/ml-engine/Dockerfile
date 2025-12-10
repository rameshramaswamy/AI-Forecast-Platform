FROM python:3.10-slim

WORKDIR /app

# Install build deps for Prophet (pystan/cmdstanpy)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default command: Run the inference script
CMD ["python", "-m", "app.main_arena"]