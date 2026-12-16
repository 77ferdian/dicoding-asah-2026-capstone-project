FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

COPY pipeline/requirements.txt ./pipeline/requirements.txt
RUN pip install --no-cache-dir -r pipeline/requirements.txt \
 && pip install --no-cache-dir joblib==1.4.2 numpy==2.2.1 scikit-learn==1.6.1 Sastrawi==1.0.1

# Copy pipeline code
COPY pipeline/ ./pipeline/

# Copy gen-ai src and models (for ABSA model)
COPY gen-ai/src/ ./gen-ai/src/
COPY gen-ai/models/ ./gen-ai/models/

# Copy migrations (critical!)
COPY backend/database/migrations/ ./pipeline/database/migrations/

# Ensure migrations directory exists
RUN mkdir -p /app/pipeline/database/migrations

# Set working directory
WORKDIR /app

ENV PYTHONPATH="/app"

ENTRYPOINT ["python", "-m", "pipeline.run_pipeline"]
CMD ["--help"]