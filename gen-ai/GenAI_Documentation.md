# Lintang Bakso Generative AI Integration

## Overview
Lintang Bakso generative AI is a FastAPI-based service that provides:
- Chatbot with 7 intents (tanya_sentiment, minta_saran_bisnis, analisis_kompetitor, di_luar_konteks, greeting, help, clarification)
- Sentiment analysis per aspect (rasa, harga, pelayanan, tempat)
- Business profile insights
- Summarization of reviews
- Feedback collection and logging

## Architecture
- **FastAPI** backend with FastAPI app
- **ChromaDB** vector store for semantic search
- **Gemini Embedding** (768-dim, L2 normalized) via `GeminiEmbeddingClient`
- **Quota management** via `QuotaNotifier` with cooldown and fallback to Groq
- **Caching** via `ResponseCache` (TTL 1 hour)
- **Metrics** via in-memory counters and latency buckets
- **Rate limiting** via sliding window per API key/IP

## Key Components

### 1. Embeddings (`gen-ai/generative/embeddings.py`)
- Uses `GeminiEmbeddingClient` for Gemini `gemini-embedding-001` (768-dim)
- Batching with configurable batch size (32) and timeout (10s)
- L2 normalization applied
- Metrics tracking: `embedding_calls_total`, `embedding_batches_total`, `embedding_texts_total`

### 2. Vector Store (`gen-ai/generative/vector_store.py`)
- ChromaDB persistent storage
- Two collections: `reviews_gemini001_768` and `business_profiles_gemini001_768`
- Supports semantic search with `search_reviews` and keyword fallback (`search_reviews_with_fallback`)
- Time range filtering (`last_week`, `last_month`, `last_year`) and aspect filtering
- `_name_matches` for business name alias matching

### 3. Quota Management (`gen-ai/generative/quota.py`)
- `QuotaNotifier` handles quota exhaustion
- Cooldown period (`QUOTA_NOTIFICATION_COOLDOWN_SECONDS` = 3600s)
- Fallback to Groq when Gemini quota exceeded
- Webhook integration optional via `QUOTA_NOTIFICATION_WEBHOOK_URL`

### 4. LLM Transport (`gen-ai/generative/providers.py`)
- `gemini_transport` and `groq_transport` for LLM calls
- Error mapping to `LLMError` subclasses
- Default transport fallback

### 5. Caching (`gen-ai/generative/cache.py`)
- `ResponseCache` with TTL 1 hour (`DEFAULT_TTL_SECONDS = 3600`)
- Key generation using SHA-256 of request context
- Metrics: `cache_hits_total`, `cache_misses_total`

### 6. Rate Limiting (`gen-ai/api/rate_limit.py`)
- `SlidingWindowRateLimiter` with configurable limits
- Environment variables: `CHAT_RATE_LIMIT_ENABLED`, `CHAT_RATE_LIMIT_REQUESTS`, `CHAT_RATE_LIMIT_WINDOW_SECONDS`
- 429 response with `Retry-After` header

## API Endpoints

### `/chat` (POST)
- **Request**: `ChatIn` with `question`, optional `aspect`, `timeRange`
- **Short-circuit**: greeting/help/clarification/OOC (out-of-context) without LLM
- **Flow**:
  1. Intent classification (`classify_intent`)
  2. OOC handling: return `_OOC_ANSWER`
  3. In-context: retrieve reviews (`load_dummy_reviews` or DB)
  4. Generate insight via `generate_insight`
  - Cache check before embedding/LLM
  - Fallback to keyword search if semantic fails
  - Retry up to 8 times on numeric/string extraction delays
- **Response**: `ChatResponse` with intent, answer, evidence, metadata

### `/summarize` (POST)
- Aggregates multiple reviews per aspect
- Uses `ModelRegistry.summarize`

### `/chat/feedback` (POST)
- Accepts feedback (`helpful`, `reason`, `evidence_source`)
- Logs safely (hash only) to JSONL
- Metrics: `feedback_total`, `feedback_helpful_total`, `feedback_unhelpful_total`

### `/metrics` (GET)
- In-memory metrics snapshot
- Open in dev, protected in prod
- Includes request counts, latency buckets, error counts

## Intent Handling

| Intent | Description | Example |
|--------|-------------|---------|
| `tanya_sentiment` | Sentiment analysis per aspect | "Bagaimana sentimen pelanggan soal harga?" |
| `minta_saran_bisnis` | Business suggestions | "Apa saran promosi berdasarkan ulasan?" |
| `analisis_kompetitor` | Competitor comparison | "Bandingkan Lintang Bakso dengan Mas Roy." |
| `di_luar_konteks` | Reject out-of-context queries | "Ceritakan sejarah cinema Indonesia." |
| `greeting` | Greeting response | "Waalaikumsalam!" |
| `help` | Help message | "Ada yang bisa saya bantu?" |
| `clarification` | Request clarification for short queries | "Kalau harganya?" |

## Error Handling

| Error | Status | Response |
|-------|--------|----------|
| `LLMInvalidInputError` | 422 | `{"error": "validation_error", "detail": "..."}` |
| `LLMQuotaExceededError` | 503 | `{"error": "http_503", "detail": "Kuota AI habis saat ini, coba lagi nanti."}` |
| `LLMTimeoutError` | 503 | `{"error": "http_503", "detail": "Layanan AI sedang sibuk..."}` |
| Rate limit | 429 | `{"error": "http_429", "detail": "Rate limit exceeded."}` + `Retry-After` |
| Authentication | 401 | `{"error": "http_401", "detail": "API key tidak valid atau tidak dikirim."}` |

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Google Gemini API key | required |
| `GROQ_API_KEY` | Groq API key (fallback) | optional |
| `API_KEY` | FastAPI API key for `X-API-Key` header | optional (dev mode) |
| `CHROMA_PATH` | ChromaDB path | `./chroma_db` |
| `CHAT_RATE_LIMIT_ENABLED` | Enable rate limiting | `false` (dev), `true` (prod) |
| `CHAT_RATE_LIMIT_REQUESTS` | Max requests per window | `20` |
| `CHAT_RATE_LIMIT_WINDOW_SECONDS` | Window size in seconds | `60` |
| `QUOTA_NOTIFICATION_COOLDOWN_SECONDS` | Cooldown for quota notifications | `3600` |
| `QUOTA_NOTIFICATION_WEBHOOK_URL` | Optional webhook for quota alerts | — |
| `METRICS_ENABLED` | Enable metrics collection | `true` |
| `CHAT_FEEDBACK_LOG_PATH` | Path for feedback log | `./logs/chat_feedback.jsonl` |
| `CHAT_FEEDBACK_STORE_QUESTION` | Store raw questions in log | `false` |

## Running the Service

```bash
cd gen-ai
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```

Set environment variables in `.env` or CI.

## Testing

Run full test suite:

```bash
cd gen-ai
GEMINI_API_KEY= GROQ_API_KEY= API_KEY= CHROMA_PATH=/tmp/opencode/chroma-test-final .venv/bin/python -m pytest -q
```

## Contributing

- Follow coding standards (PEP8, type hints)
- Add tests for new features
- Update documentation when changing public APIs
- Keep `gen-ai/generative/` focused on AI logic; move infrastructure to other directories