FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CHROMA_PATH=/app/chroma_db

WORKDIR /app

# Minimal system deps for healthcheck and native wheels if needed
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

# Install dependencies. Embedding memakai Gemini API, jadi PyTorch/sentence-transformers
# tidak dibutuhkan (image jadi jauh lebih kecil untuk Free Tier).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    # `kubernetes` (~126 MB) hanya dipakai chromadb untuk mode klaster k8s;
    # kita pakai PersistentClient lokal, jadi aman dilepas.
    && pip uninstall -y kubernetes

COPY api/ ./api/
COPY src/ ./src/
COPY generative/ ./generative/
COPY models/ ./models/
COPY chroma_db/ ./chroma_db/
COPY datasets/ ./datasets/

RUN mkdir -p /app/logs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
