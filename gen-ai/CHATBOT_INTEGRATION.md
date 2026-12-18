# Lintang Bakso Chatbot — Integrasi dengan Backend

**Versi**: 1.1.0  
**Lingkungan**: `gen-ai/` (Python 3.12, FastAPI, ChromaDB, Gemini / Groq)

---

## 1. Endpoint Utama

| Method | Path | Deskripsi |
|---|---|---|
| `POST` | `/chat` | Chatbot interaktif dengan 7 intent (`tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`, `greeting`, `help`, `clarification`). |
| `POST` | `/chat/feedback` | Terima feedback 👍/👎 dan alasan singkat; log aman tanpa PII. |
| `GET` | `/metrics` | Snapshot in-memory metrics (counter + latency buckets). Terbuka tanpa auth di dev; lindungi sebelum production. |
| `POST` | `/summarize` | Agregat statistik & ringkasan aspek dari banyak teks (input untuk fitur generatif). |
| `GET` | `/health` | Cek kesehatan service. |

---

## 2. Payload Request: `/chat`

### Request Body (`ChatIn`)

| Field | Tipe | Wajib | Deskripsi |
|---|---|---|---|
| `question` | `str` | Ya | Pertanyaan pengguna (3–2000 karakter). |
| `aspect` | `str \| None` | Tidak | Aspek fokus: `rasa`, `harga`, `pelayanan`, `tempat`. Jika `None`, infer dari prompt. |
| `timeRange` | `str \| None` | Tidak | Rentang waktu: `all`, `last_week`, `last_month`, `last_year`. Default `all`. |

**Contoh request JSON:**

```json
{
  "question": "Bagaimana sentimen pelanggan soal harga?",
  "aspect": "harga",
  "timeRange": "last_month"
}
```

### Response Body (`ChatResponse`)

| Field | Tipe | Deskripsi |
|---|---|---|
| `intent` | `str` | Salah satu: `tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`, `greeting`, `help`, `clarification`. |
| `answer` | `str` | Jawaban bahasa Indonesia dari LLM (eksekutif + rekomendasi). |
| `evidence` | `list[dict]` | Cuplikan bukti ulasan yang digunakan (max 8 item). Setiap item: `usaha`, `ulasan`, `sentimen`, `aspek`, `rating_bintang`. |
| `cached` | `bool` | `True` jika jawaban diambil dari cache TTL (1 jam). |
| `executiveSummary` | `str \| None` | Ringkasan eksekutif (alias `answer` di beberapa kondisi). |
| `actionableRecommendations` | `list[str]` | Daftar tindakan konkret untuk pemilik UMKM. |
| `statistik` | `dict \| None` | Statistik ringkasan: `total_reviews`, `sentiment_distribution`, `aspect_breakdown`, `per_business`. |
| `evidence_source` | `str \| None` | Sumber bukti: `semantic_chroma`, `keyword_fallback`, `keyword_fallback_no_match`, `no_match`, `not_applicable`. |
| `degraded` | `bool` | `True` bila retrieval fallback keyword. |
| `warnings` | `list[str]` | Peringatan retrieval (mis. `Tidak ada bukti ulasan relevan...`). |
| `retry_after_seconds` | `float \| None` | Waktu tunggu disarankan bila quota/rate-limit. |
| `fallback_used` | `bool` | Apakah Groq fallback dipakai (quota Gemini). |
| `fallback_provider` | `str \| None` | `groq` bila fallback; `None` kalau tidak. |
| `fallback_attempted` | `bool` | Apakah fallback pernah dicoba. |
| `suggested_questions` | `list[str]` | Contoh pertanyaan lanjutan per intent (min 3 untuk greeting/help). |

---

## 3. Alur Kerja (Flow)

1. **User** atau klien eksternal mengirim `POST /chat` dengan `question` (wajib) dan opsional `aspect` / `timeRange`.
2. **`verify_api_key`** (header `X-API-Key`) mengecek kunci against `API_KEY` di `.env`. Jika `API_KEY` kosong di env, auth dinonaktifkan (mode pengembangan).
3. **Rate limit** (opsional, env `CHAT_RATE_LIMIT_ENABLED=true`): sliding window per key (hash API key atau IP). Melebihi batas → 429 + `Retry-After`.
4. **Greeting/help shortcut** (tanpa LLM/embedding/cache):
   - `greeting` → `intent="greeting"`, answer: sapaan khusus (`Waalaikumsalam`, `Selamat siang`, dll.) + deskripsi kemampuan Lintang Bakso + `suggested_questions`.
   - `help` → `intent="help"`, answer: daftar kemampuan + `suggested_questions`.
5. **Clarification** (tanpa LLM/embedding/cache): pertanyaan lanjutan terlalu pendek (`kalau harganya?`, `lalu?`, `maksudnya yang tadi`) → `intent="clarification"`, answer daftar 3 opsi klarifikasi + `suggested_questions`.
6. **`classify_intent`** menentukan intent dari pertanyaan (`tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`).
7. **Jika `di_luar_konteks`**: langsung mengembalikan `ChatResponse` dengan `answer=_OOC_ANSWER`, `evidence=[]`, `cached=False`, `evidence_source="not_applicable"`. **Tidak memanggil LLM, embedding, retrieval**.
8. **Jika intent in-konteks**:
   - `load_dummy_reviews("all")` → mengambil data ulasan CSV (`gen-ai/datasets/`) sebagai fallback sampai database PostgreSQL siap.
   - `filter_lintang()` / `filter_kompetitor()` mengisolasi ulasan bisnis.
   - `generate_insight()` dijalankan dengan `transport` (LLM client), `cache` (ResponseCache), `vector_store` (Chroma).
   - **Urutan**: cache dicek **sebelum** embedding dan LLM dipanggil. Jika cache hit → `cached=True`, return hasil cached tanpa embedding/LLM.
   - Retrieval memakai `search_reviews_with_fallback` dengan filter `timeRange` (`last_week` 7 hari, `last_month` 30 hari, `last_year` 365 hari rolling) dan `aspect`. Semantic search gagal → keyword fallback yang **menghormati filter yang sama**.
   - `generate_insight` mengembalikan dict dengan: `executiveSummary`, `actionableRecommendations`, `statistik`, `cached`, dan meta (`evidence_source`, `degraded`, `warnings`, `retry_after_seconds`, `fallback_used`, `fallback_provider`, `fallback_attempted`).
   - `_evidence_items()` mengekstrak cuplikan bukti dari ulasan yang sudah diretrieve, dibatasi 8 item.
9. **Log unanswered**: bila `evidence_source` ∈ {`no_match`, `keyword_fallback_no_match`} → event `unanswered` tertulis ke JSONL (`question_hash` SHA-256, intent, metadata; **tidak pernah teks mentah**).
10. **`ChatResponse`** dibangun dari hasil `generate_insight` + metadata + `suggested_questions` lalu dikirim balik ke klien.

---

## 4. Endpoint `/chat/feedback`

### Request (`FeedbackIn`)

| Field | Tipe | Wajib | Deskripsi |
|---|---|---|---|
| `question` | `str` | Ya | Pertanyaan yang di-jawab chatbot (3–2000). |
| `intent` | `str` | Ya | Intent chatbot saat menjawab. |
| `helpful` | `bool` | Ya | `true` 👍 / `false` 👎 (wajib boolean). |
| `reason` | `str \| None` | Tidak | Alasan opsional (max 500 karakter). |
| `evidence_source` | `str \| None` | Tidak | Sumber bukti retrieval. |
| `degraded` | `bool` | Tidak | Default `false`. |
| `fallback_used` | `bool` | Tidak | Default `false`. |

### Response (`FeedbackOut`)

| Field | Tipe | Deskripsi |
|---|---|---|
| `ok` | `bool` | Selalu `true`. |
| `logged` | `bool` | `true` jika log berhasil; `false` gagal (tidak 500). |
| `message` | `str` | "Feedback tersimpan." |

**Log aman (JSONL)**: `timestamp` (UTC), `event` (`feedback`/`unanswered`), `question_hash` (SHA-256), `intent`, `helpful`, `reason` (dibersihkan), `evidence_source`, `degraded`, `fallback_used`. Default **tidak menyimpan pertanyaan mentah** (`CHAT_FEEDBACK_STORE_QUESTION=false`).

---

## 5. Endpoint `/metrics`

Snapshot JSON in-memory counters + latency (p50/p95). Tanpa PII.

```json
{
  "enabled": true,
  "counters": {
    "chat_requests_total": 42,
    "intent_tanya_sentimen_total": 15,
    "cache_hits_total": 5,
    "retrieval_degraded_total": 2,
    "llm_fallback_total": 1,
    "llm_fallback_attempted_total": 1,
    "retrieval_semantic_total": 30,
    "retrieval_keyword_total": 3,
    "retrieval_no_match_total": 2,
    "rate_limited_total": 0,
    "unanswered_total": 2,
    "feedback_total": 3,
    "feedback_helpful_total": 2,
    "feedback_unhelpful_total": 1,
    "feedback_log_failed_total": 0,
    "llm_calls_total": 42,
    "embedding_calls_total": 84,
    "embedding_batches_total": 3,
    "embedding_texts_total": 256,
    "embedding_errors_total": 0,
    "chat_status_http_503_total": 0,
    ...
  },
  "latency": {
    "chat_request_latency_seconds": {"count": 42, "sum_seconds": 12.3, "avg_seconds": 0.29, "min_seconds": 0.05, "max_seconds": 2.1, "p50_seconds": 0.2, "p95_seconds": 1.0},
    "llm_latency_seconds": { ... },
    "embedding_latency_seconds": { ... }
  }
}
```

Env: `METRICS_ENABLED=false` → no-op (default `true`).

---

## 6. Alur Kerja: `/summarize`

Sama seperti v1.0.

---

## 7. Dependencies & Environment

### Variabel Lingkungan (`.env`)

| Variabel | Deskripsi | Default / Catatan |
|---|---|---|
| `GEMINI_API_KEY` | Kunci akses Google Gemini API | Wajib untuk produksi |
| `GROQ_API_KEY` | Kunci akses Groq API (fallback generative) | opsional, jika ada |
| `API_KEY` | Kunci API kustom untuk endpoint FastAPI (`X-API-Key` header) | Mode dev: boleh kosong (auth dimatikan) |
| `CHROMA_PATH` | Path direktori ChromaDB persisten | `./chroma_db` |
| `EMBEDDING_DIMENSION` | Dimensi vektor embedding | `768` (gemini-embedding-001) |
| `EMBEDDING_BATCH_SIZE` | Ukuran batch embedding Gemini | `32` |
| `EMBEDDING_TIMEOUT_SECONDS` | Timeout per request embedding | `10.0` |
| `QUOTA_NOTIFICATION_COOLDOWN_SECONDS` | Cooldown antar notifikasi kuota | `3600` (1 jam) |
| `QUOTA_NOTIFICATION_WEBHOOK_URL` | Webhook URL saat kuota habis | Jika tidak diisi, hanya log |
| `CHAT_RATE_LIMIT_ENABLED` | Aktifkan rate limit `/chat` | `false` (dev), `true` (prod) |
| `CHAT_RATE_LIMIT_REQUESTS` | Max request per window | `20` |
| `CHAT_RATE_LIMIT_WINDOW_SECONDS` | Window detik | `60` |
| `METRICS_ENABLED` | Aktifkan metrics | `true` |
| `CHAT_FEEDBACK_LOG_PATH` | Path file JSONL feedback | `./logs/chat_feedback.jsonl` |
| `CHAT_FEEDBACK_STORE_QUESTION` | Simpan pertanyaan mentah di log | `false` |

### Instal Dependencies

```bash
cd gen-ai
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Catatan**: `gen-ai/generative` tidak pernah mengimpor `sentence-transformers`, dan package tersebut **tidak terdaftar** di `gen-ai/requirements.txt` (sengaja tidak dipasang agar image ringan). Satu-satunya embedding produksi adalah Gemini `gemini-embedding-001` (768 dimensi); lihat `generative/embeddings.py`.

---

## 8. Integrasi Frontend / Klien

### Contoh cURL

```bash
# Chat
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <ISI_DARI_ENV_API_KEY atau kosongkan di mode dev>" \
  -d '{"question":"Bagaimana sentimen pelanggan soal harga?"}'

# Feedback
curl -X POST "http://localhost:8000/chat/feedback" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <KEY>" \
  -d '{"question":"Bagaimana sentimen harga?","intent":"tanya_sentimen","helpful":true,"reason":"Jelaska"}'

# Metrics
curl "http://localhost:8000/metrics"
```

### Contoh Respons `/chat` (success, intent `tanya_sentimen`)

```json
{
  "intent": "tanya_sentimen",
  "answer": "Berdasarkan 23 ulasan, sentimen pelanggan mengenai harga UMKM Bakso Lintang cenderung positif...",
  "evidence": [
    {
      "usaha": "Bakso Lintang",
      "ulasan": "harga murah",
      "sentimen": "positive",
      "aspek": ["harga"],
      "rating_bintang": 5
    }
  ],
  "cached": false,
  "executiveSummary": null,
  "actionableRecommendations": [
    "Pertimbangkan penyesuaian harga jika tren negative terus berlanjut."
  ],
  "statistik": {
    "total_reviews": 23,
    "sentiment_distribution": {"positive": 12, "negative": 5, "not_mentioned": 6},
    "aspect_breakdown": {
      "harga": {"positive": 8, "negative": 7, "not_mentioned": 8, "positive_share": 0.53}
    },
    "per_business": {
      "Lintang Bakso": {"total_reviews": 15, "...": "..."}
    }
  },
  "evidence_source": "semantic_chroma",
  "degraded": false,
  "warnings": [],
  "retry_after_seconds": null,
  "fallback_used": false,
  "fallback_provider": null,
  "fallback_attempted": false,
  "suggested_questions": [
    "Bagaimana sentimen pelanggan soal harga?",
    "Aspek apa yang paling banyak dikeluhkan?",
    "Bagaimana sentimen pelayanan vs rasa?"
  ]
}
```

### Contoh Respons (greeting)

```json
{
  "intent": "greeting",
  "answer": "Selamat siang!\nHalo, ada yang bisa dibantu? Deskripsi: bisa tanya soal rasa, harga, pelayanan, tempat, sentimen, saran bisnis, atau perbandingan kompetitor.\nSaya asisten analisis ulasan untuk Lintang Bakso...",
  "evidence": [],
  "cached": false,
  "executiveSummary": null,
  "actionableRecommendations": [],
  "statistik": null,
  "evidence_source": null,
  "degraded": false,
  "warnings": [],
  "retry_after_seconds": null,
  "fallback_used": false,
  "fallback_provider": null,
  "fallback_attempted": false,
  "suggested_questions": [
    "Bagaimana sentimen pelanggan soal harga?",
    "Apa yang perlu saya perbaiki dari pelayanan?",
    "Bandingkan Lintang Bakso dengan Mas Roy.",
    "Apa saran bisnis berdasarkan ulasan pelanggan?"
  ]
}
```

### Contoh Respons (clarification)

```json
{
  "intent": "clarification",
  "answer": "Maaf, pertanyaannya terlalu singkat. Maksud Anda:\n1. Sentimen harga Lintang Bakso?\n2. Perbandingan harga dengan kompetitor?\n3. Lainnya — silakan tulis pertanyaan lengkap.",
  "evidence": [],
  "cached": false,
  "executiveSummary": null,
  "actionableRecommendations": [],
  "statistik": null,
  "evidence_source": null,
  "degraded": false,
  "warnings": [],
  "retry_after_seconds": null,
  "fallback_used": false,
  "fallback_provider": null,
  "fallback_attempted": false,
  "suggested_questions": [
    "Bagaimana sentimen pelanggan soal harga?",
    "Apa yang perlu saya perbaiki dari pelayanan?",
    "Bandingkan Lintang Bakso dengan Mas Roy."
  ]
}
```

---

## 9. Penanganan Error & Status Code

| Kondisi | Status Code | Respons `{"error": ..., "detail": ...}` |
|---|---|---|
| `LLMInvalidInputError` (input kosong / panjang tidak valid) | 422 | `{"error": "validation_error", "detail": "Pertanyaan tidak boleh kosong."}` |
| `LLMQuotaExceededError` (kuota embedding/generative habis) | 503 | `{"error": "http_503", "detail": "Kuota AI habis saat ini, coba lagi nanti."}` |
| `LLMTimeoutError` (tidak merespons dalam waktu) | 503 | `{"error": "http_503", "detail": "Layanan AI sedang sibuk, mohon tunggu sebentar atau coba lagi nanti."}` |
| `LLMNotConfiguredError` (tidak ada API key) | 503 | `{"error": "http_503", "detail": "Layanan AI belum dikonfigurasi. Isi API key LLM atau aktifkan provider."}` |
| `LLMError` (gagal umum LLM) | 503 | `{"error": "http_503", "detail": "Gagal memanggil LLM. Silakan coba lagi nanti."}` |
| Validasi Pydantic gagal | 422 | Detail error lokasi + pesan |
| Rate limit terlampaui | 429 | `{"error": "http_429", "detail": "Rate limit exceeded. Silakan coba lagi nanti."}` + header `Retry-After` |

---

## 10. Catatan Penting (Scope & Blocker)

- **Casing field JSON**: field baru memakai `snake_case` interim; final menunggu diskusi tim frontend. Field lama (`min_confidence`, `clean_text`, `total_reviews`, `not_mentioned`, `positive_share`, `models_loaded`) **tidak di-rename** agar backward-compatible.
- **Embedding hanya Gemini `gemini-embedding-001` (768 dim)**; tidak ada model lokal `sentence-transformers` di `gen-ai/generative`. Fallback ke pencarian kata kunci (`keyword_fallback`) jika kuota/timeout/error embedding.
- **Collection Chroma versioned**: `reviews_gemini001_768`, `business_profiles_gemini001_768`. Legacy 384-dim tidak disentuh.
- **`timeRange` `last_year` = 365 hari rolling** (bukan tahun kalender). Reindex dibutuhkan untuk metadata `review_ts` dan `aspects_present`.
- **Rate limit in-memory per worker**; tidak konsisten multi-worker. Redis rencana fase berikutnya.
- **Metrics in-memory hilang saat restart**; ekspor ke observability nanti.
- **Feedback log JSONL** tanpa rotasi default; pertimbangkan retention/rotasi opsional.
- **Auth `/metrics`** terbuka dev; review sebelum production.
- **Trusted proxy untuk rate-limit key** belum dikonfigurasi; default `request.client.host` bila auth nonaktif.
- **Endpoint `/chat` belum dapat menyuntik `vector_store`** (biasanya dari `app.state`), jadi alur retrieval saat ini masih pakai `load_dummy_reviews()` + Chroma default yang dibuat saat `VectorStore()` inisialisasi. Integrasi vector_store nyata di `/chat` memerlukan perubahan di `gen-ai/api/main.py`.

---

## 11. Test & Verifikasi

```bash
# Full suite
cd gen-ai
GEMINI_API_KEY= GROQ_API_KEY= API_KEY= CHROMA_PATH=/tmp/opencode/chroma-test-final \
  .venv/bin/python -m pytest -q

# Lint + format
uvx ruff check generative api tests
uvx ruff format generative api tests --check

# Type check
uvx mypy api generative tests --python-executable .venv/bin/python \
  --ignore-missing-imports --show-error-codes
```

Baseline: **≥161 passed**. Jumlah test tidak boleh turun.
