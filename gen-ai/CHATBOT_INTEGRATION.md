# Lintang Bakso Chatbot — Integrasi dengan Backend

**Versi**: 1.0.0  
**Lingkungan**: `gen-ai/` (Python 3.12, FastAPI, ChromaDB, Gemini / Groq)

---

## 1. Endpoint Utama

| Method | Path | Deskripsi |
|---|---|---|
| `POST` | `/chat` | Chatbot interaktif dengan 4 intent (`tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`). |
| `POST` | `/summarize` | Agregat statistik & ringkasan aspek dari banyak teks (input untuk fitur generatif). |
| `GET` | `/health` | Cek kesehatan service (tertera otomatis oleh FastAPI). |

---

## 2. Payload Request: `/chat`

### Request Body (`ChatIn`)

| Field | Tipe | Wajib | Deskripsi |
|---|---|---|---|
| `question` | `str` | Ya | Pertanyaan pengguna (3–2000 karakter). |
| `aspect` | `str \| None` | Tidak | Aspek fokus: `rasa`, `harga`, `pelayanan`, `tempat`. Jika `None`, infer dari prompt. |
| `timeRange` | `str \| None` | Tidak | Rentang waktu: `last_month`, `last_week`, `all`. |

**Contoh request JSON:**

```json
{
  "question": "Bagaimana sentimen pelanggan soal harga?",
  "aspect": "harga",
  "timeRange": "all"
}
```

### Response Body (`ChatResponse`)

| Field | Tipe | Deskripsi |
|---|---|---|
| `intent` | `str` | Salah satu: `tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`. |
| `answer` | `str` | Jawaban bahasa Indonesia dari LLM (eksekutif + rekomendasi). |
| `evidence` | `list[dict]` | Cuplikan bukti ulasan yang digunakan (max 8 item). Setiap item berisi `usaha`, `ulasan`, `sentimen`, `aspek`, `rating_bintang`. |
| `cached` | `bool` | `True` jika jawaban diambil dari cache TTL (1 jam). |
| `executiveSummary` | `str \| None` | Ringkasan eksekutif (alias `answer` di beberapa kondisi). |
| `actionableRecommendations` | `list[str]` | Daftar tindakan konkret untuk pemilik UMKM. |
| `statistik` | `dict \| None` | Statistik ringkasan: `total_reviews`, `sentiment_distribution`, `aspect_breakdown`, `per_business`. |

---

## 3. Alur Kerja (Flow)

1. **Claude User** atau klien eksternal mengirim `POST /chat` dengan `question` (wajib) dan opsional `aspect` / `timeRange`.
2. **`verify_api_key`** (header `X-API-Key`) mengecek kunci against `API_KEY` di `.env`. Jika `API_KEY` kosong di env, auth dinonaktifkan (mode pengembangan).
3. **`classify_intent`** menentukan intent dari pertanyaan (`tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`).
4. **Jika `di_luar_konteks`**: langsung mengembalikan `ChatResponse` dengan `answer=_OOC_ANSWER`, `evidence=[]`, `cached=False`. **Tidak memanggil LLM, embedding, retrieval**.
5. **Jika intent in-konteks**:
   - `load_dummy_reviews("all")` → mengambil data ulasan CSV (`gen-ai/datasets/`) sebagai fallback sampai database PostgreSQL siap.
   - `filter_lintang()` / `filter_kompetitor()` mengisolasi ulasan bisnis.
   - `generate_insight()` dijalankan dengan `transport` (LLM client), `cache` (ResponseCache), `vector_store` (Chroma).
   - **Urutan**: cache dicek **sebelum** embedding dan LLM dipanggil. Jika cache hit → `cached=True`, return hasil cached tanpa embedding/LLM.
   - Jika **OOC** dalam alur in-konteks (tidak mungkin sesuai routing), sistem tetap menjawab dengan `_DI_LUAR_KONTEKS_ANSWER` dan `cached=True`.
6. **`generate_insight`** mengembalikan dict dengan: `executiveSummary`, `actionableRecommendations`, `statistik`, `cached`, dan berbagai field meta (`warnings`, `degraded`, `evidence_source`, `retry_after_seconds`, `fallback_used`, `fallback_provider`).
7. **`_evidence_items()`** mengekstrak cuplikan bukti dari ulasan yang sudah diretrieve, dibatasi 8 item.
8. **`ChatResponse`** dibangun dari hasil `generate_insight` lalu dikirim balik ke klien.

---

## 4. Alur Kerja: `/summarize`

1. Request body `BatchIn` berisi `texts: list[str]` (maks 500 teks) dan `min_confidence: float` opsional.
2. `ModelRegistry.summarize()` menghitung aspek per teks (`AspectResult`), lalu membangun `SummaryResponse` dengan `total_reviews`, `aspects: dict[AspektSummary]`.
3. Response mengembalikan ringkasan kuantitatif tentang banyak ulasan sekaligus.

---

## 5. Dependencies & Environment

### Variabel Lingkungan (`.env`)

| Variabel | Deskripsi | Default / Catatan |
|---|---|---|
| `GEMINI_API_KEY` | Kunci akses Google Gemini API | Wajib untuk produksi |
| `GROQ_API_KEY` | Kunci akses Groq API (fallback generative) | opsional, jika ada |
| `API_KEY` | Kunci API kustom untuk endpoint FastAPI (`X-API-Key` header) | Mode dev: boleh kosong (auth dimatikan) |
| `CHROMA_PATH` | Path direktori ChromaDB persisten | `./chroma_db` (jangan pakai di dalam `gen-ai/generative`) |
| `EMBEDDING_DIMENSION` | Dimensi vektor embedding | `768` (gemini-embedding-001) |
| `EMBEDDING_BATCH_SIZE` | Ukuran batch embedding Gemini | `32` |
| `EMBEDDING_TIMEOUT_SECONDS` | Timeout per request embedding | `10.0` |
| `QUOTA_NOTIFICATION_COOLDOWN_SECONDS` | Cooldown antar notifikasi kuota | `3600` (1 jam) |
| `QUOTA_NOTIFICATION_WEBHOOK_URL` | (Opsional) Webhook URL saat kuota habis | Jika tidak diisi, hanya log |

### Instal Dependencies

```bash
cd gen-ai
python -m venv .venv
.source .venv/bin/activate
pip install -r requirements.txt  # tetap bisa digunakan, tetap ada sentence-transformers di luar scope
```

**Catatan**: `gen-ai/generative` tidak pernah mengimpor `sentence-transformers`. Package tersebut masih terdaftar di `gen-ai/requirements.txt` tapi **bukan dipakai** oleh modul embedding.

---

## 6. Integrasi Frontend / Klien

### Contoh cURL

```bash
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <ISI_DARI_ENV_API_KEY atau kosongkan di mode dev>" \
  -d '{"question":"Bagaimana sentimen pelanggan soal harga?"}'
```

### Contoh Respons (success, intent `tanya_sentimen`)

```json
{
  "intent": "tanya_sentimen",
  "answer": "Berdasarkan 23 ulasan, sentimen pelanggan mengenai harga UMKM Bakso Lintang cenderung positif (12 positive, 5 negative, 6 not_mentioned). Pelanggan mengarang harga sebagai \"murah\" hingga \" sedang \".",
  "evidence": [
    {
      "usaha": "Bakso Mas Roy",
      "ulasan": "enak murah ramah",
      "sentimen": "positive",
      "aspek": ["harga"],
      "rating_bintang": 5
    },
    ...
  ],
  "cached": false,
  "executiveSummary": null,
  "actionableRecommendations": [
    "Pertimbangkan penyesuaian harga jika tren negative terus berlanjut.",
    "Lakukan promosi menu spesial untuk meningkatkan volume penjualan."
  ],
  "statistik": {
    "total_reviews": 23,
    "sentiment_distribution": {"positive": 12, "negative": 5, "not_mentioned": 6},
    "aspect_breakdown": {
      "rasa": {"positive": 15, "negative": 3, "not_mentioned": 5, "positive_share": 0.83},
      "harga": {"positive": 8, "negative": 7, "not_mentioned": 8, "positive_share": 0.53},
      "pelayanan": {"positive": 10, "negative": 8, "not_mentioned": 5, "positive_share": 0.56},
      "tempat": {"positive": 5, "negative": 2, "not_mentioned": 16, "positive_share": 0.71}
    },
    "per_business": {
      "Lintang Bakso": {"total_reviews": 15, ...},
      "Bakso Mas Roy": {"total_reviews": 8, ...}
    }
  }
}
```

### Contoh Respons (OOC)

```json
{
  "intent": "di_luar_konteks",
  "answer": "Maaf, saya hanya bisa membantu pertanyaan seputar Lintang Bakso dan ulasan pelanggannya...",
  "evidence": [],
  "cached": false,
  "executiveSummary": null,
  "actionableRecommendations": null,
  "statistik": null
}
```

### Contoh Respons (cache hit)

```json
{
  "intent": "tanya_sentimen",
  "answer": "Berdasarkan data sebelumnya ...",
  "evidence": [...],
  "cached": true,
  "executiveSummary": null,
  "actionableRecommendations": [...],
  "statistik": {...}
}
```

---

## 7. Penanganan Error & Status Code

| Kondisi | Status Code | Respons `{"error": ..., "detail": ...}` |
|---|---|---|
| `LLMInvalidInputError` (input kosong / panjang tidak valid) | 422 | `{"error": "validation_error", "detail": "Pertanyaan tidak boleh kosong."}` |
| `LLMQuotaExceededError` (kuota embedding/generative habis) | 503 | `{"error": "http_503", "detail": "Kuota AI habis saat ini, coba lagi nanti."}` |
| `LLMTimeoutError` (tidak merespons dalam waktu) | 503 | `{"error": "http_503", "detail": "Layanan AI sedang sibuk, mohon tunggu sebentar atau coba lagi nanti."}` |
| `LLMNotConfiguredError` (tidak ada API key) | 503 | `{"error": "http_503", "detail": "Layanan AI belum dikonfigurasi. Isi API key LLM atau aktifkan provider."}` |
| `LLMError` (gagal umum LLM) | 503 | `{"error": "http_503", "detail": "Gagal memanggil LLM. Silakan coba lagi nanti."}` |
| Validasi Pydantic gagal | 422 | Detail error lokasi + pesan |

---

## 8. Catatan Penting (Scope & Blocker)

- **Hanya `gen-ai/generative` yang boleh diedit/ditambahkan** dalam working directory ini. Perubahan di `api/main.py`, `api/schemas.py`, `requirements.txt`, atau file di luar `gen-ai/generative` adalah **out of scope** dan tidak boleh di-commit tanpa persetujuan eksplikasi.
- **Endpoint `/chat` belum dapat menyuntik `vector_store`** (biasanya dari `app.state`), jadi alur retrieval saat ini masih pakai `load_dummy_reviews()` + Chroma default yang dibuat saat `VectorStore()` inisialisasi. Integrasi vector_store nyata di `/chat` memerlukan perubahan di `gen-ai/api/main.py` yang di luar scope sekarang.
- **Field `warnings`, `evidence_source`, `degraded`, `retry_after_seconds`, `fallback_used`, `fallback_provider`, `fallback_attempted`** dikembalikan oleh `generate_insight()` tetapi **belum diekspos di `ChatResponse` schema** di `api/schemas.py` (field tersimpan tapi bisa dikembangkan lebih lanjut).
- **Quota notifikasi** (`QuotaNotifier`) sudah terinstal dengan cooldown, `suppressed_count`, dan isolasi kegagalan webhook. Hanya butuh `QUOTA_NOTIFICATION_WEBHOOK_URL` untuk pengiriman ke endpoint eksternal.
- **Embedding hanya Gemini `gemini-embedding-001` (768 dim)**; tidak ada model lokal `sentence-transformers` di dalam `gen-ai/generative`. Fallback ke pencarian kata kunci (`keyword_fallback`) jika kuota/timeout/error embedding.

---