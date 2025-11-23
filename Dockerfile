FROM python:3.11-slim

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Transfer application source code
COPY . .

# Configure exposed network port
EXPOSE 8000

# Define container health check probe
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/healthz || exit 1

# Launch application server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

