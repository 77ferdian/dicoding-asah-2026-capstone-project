# Dokumentasi Perubahan Fullstack — Sinkronisasi Gen-AI v1.1 (`ai-model`)

Dokumen ini merangkum seluruh perubahan pada sisi **Backend (`backend/`)** dan **Frontend (`frontend/`)** untuk menyelaraskan aplikasi dengan pembaruan terbaru dari tim AI (`gen-ai/`, branch `origin/ai-model`).

---

## 1. Latar Belakang Pembaruan dari Tim AI (`gen-ai/`)

Pembaruan pada modul `gen-ai/` menghadirkan beberapa kapabilitas baru:
1. **Endpoint Feedback Chatbot (`POST /chat/feedback`)** untuk mencatat penilaian pengguna (`helpful: true/false`, `reason`, `intent`, `evidence_source`, `degraded`, `fallback_used`) secara aman tanpa PII (menggunakan hash SHA-256).
2. **Endpoint Monitoring (`GET /metrics`)** untuk melihat snapshot metrik in-memory (jumlah request chat, cache hit, rate-limit counter, dan distribusi latency).
3. **Sliding-Window Rate Limiting (`429 Too Many Requests`)** pada FastAPI yang menyertakan header `Retry-After`.
4. **Kontrak `ChatIn` & `ChatResponse` v1.1**, termasuk dukungan panjang pertanyaan `3–2000` karakter, 7 intent (`tanya_sentimen`, `minta_saran_bisnis`, `analisis_kompetitor`, `di_luar_konteks`, `greeting`, `help`, `clarification`), `suggested_questions`, `warnings`, `degraded`, dan `evidence_source`.
5. **Endpoint ABSA (`POST /predict-aspect`, `POST /predict-sentiment`, `POST /summarize`)** dengan dukungan parameter opsional `min_confidence` (`0.0–1.0`) untuk menandai prediksi bernilai skor rendah sebagai `uncertain`.

---

## 2. Perubahan pada Backend (`backend/`)

### A. Penambahan Route Baru (`backend/src/services/ai/AiRoutes.js`)
- **`POST /ai/chat/feedback`**
  - Dilindungi `authMiddleware` dan `feedbackRateLimiter` (`max: 30` request / menit per user).
  - Meneruskan feedback pengguna dari frontend ke FastAPI `POST /chat/feedback`.
- **`GET /ai/metrics`**
  - Dilindungi `authMiddleware` (sesuai rekomendasi keamanan produksi di `gen-ai/CHATBOT_INTEGRATION.md` agar metrik tidak terbuka ke publik tanpa autentikasi).
  - Meneruskan request ke FastAPI `GET /metrics`.
- **Rate Limiter pada Endpoint ABSA**
  - Menambahkan `aiRateLimiter` pada `POST /ai/predict-aspect`, `POST /ai/predict-sentiment`, dan `POST /ai/summarize` agar konsisten terlindungi dari penyalahgunaan request beruntun.

### B. Validasi & Proxy FastAPI (`backend/src/services/ai/AiController.js`)
- **Penerusan `Retry-After` pada `proxyToFastApi`**:
  - Membaca header `Retry-After` dari respons FastAPI ketika terjadi error (`429` atau `503`).
  - Menyusun pesan Bahasa Indonesia yang informatif (contoh: *"Terlalu banyak permintaan AI. Silakan coba lagi dalam 37 detik."*) dan menyematkan properti `err.retryAfter`.
- **Handler Baru `postChatFeedback`**:
  - Memvalidasi `question` (`3–2000` karakter), `intent` (wajib string), `helpful` (wajib boolean `true`/`false`), dan `reason` (opsional, maks `500` karakter).
  - Mendukung format field snake_case maupun camelCase (`evidence_source` / `evidenceSource`, `fallback_used` / `fallbackUsed`) sebelum dikirim ke FastAPI.
- **Handler Baru `getAiMetrics`**:
  - Mengambil snapshot metrik dari FastAPI `/metrics`.
- **Penyelarasan Validasi `postChat`**:
  - Menyesuaikan batas panjang `question` menjadi minimal `3` karakter dan maksimal `2000` karakter (sebelumnya dibatasi `1000` karakter) agar selaras dengan `ChatIn` di `gen-ai/api/schemas.py`.
  - Memvalidasi `timeRange` terhadap nilai resmi: `all`, `last_week`, `last_month`, `last_year`.
- **Validasi Input ABSA (`predictAspect`, `predictSentiment`, `summarizeReviews`)**:
  - Memvalidasi `text` (`3–2000` karakter), array `texts` (`1–500` item), dan `min_confidence` (`0 <= nilai <= 1`) di level Express sehingga kesalahan input langsung mengembalikan `400 Bad Request` (`InvariantError`) yang konsisten.

### C. Error Handler, Rate Limiter & CORS
- **`backend/src/middlewares/errorHandler.js`**:
  - Meneruskan header HTTP `Retry-After` ke klien dan menambahkan field `retryAfterSeconds` pada body JSON ketika `err.retryAfter` tersedia (baik untuk status `4xx`/`429` maupun `503`).
- **`backend/src/middlewares/rateLimiter.js`**:
  - Menyertakan `retryAfterSeconds` pada respons JSON `429` selain header `Retry-After`.
- **`backend/src/middlewares/corsConfig.js`**:
  - Menambahkan `exposedHeaders: ['Retry-After']` agar browser/frontend dapat membaca header `Retry-After` lintas origin (CORS).

---

## 3. Perubahan pada Frontend (`frontend/`)

### A. API Client (`frontend/src/utils/api.js`)
- Menaikkan timeout request AI (`/ai/chat`, `/ai/insights`, `/ai/summarize`, `/ai/predict-sentiment`) menjadi `20000–30000 ms` agar tidak terputus lebih awal saat RAG + LLM sedang memproses jawaban.
- Menambahkan method baru pada `apiClient` (lengkap dengan fallback mode mock/offline):
  - `sendChatFeedback(payload)` → `POST /ai/chat/feedback`
  - `predictSentiment({ text, min_confidence })` → `POST /ai/predict-sentiment`
  - `predictAspect({ text, min_confidence })` → `POST /ai/predict-aspect`
  - `summarizeReviews({ texts, min_confidence })` → `POST /ai/summarize`
  - `getAiMetrics()` → `GET /ai/metrics`

### B. Peningkatan UX Chatbot (`frontend/src/components/ai/AiChatSidebar.jsx`)
- **Tombol Feedback 👍 / 👎**:
  - Pengguna dapat menilai setiap jawaban asisten AI.
  - Klik 👍 langsung mengirim `helpful: true`.
  - Klik 👎 membuka input alasan singkat opsional (maks `500` karakter) sebelum mengirim `helpful: false` ke `POST /ai/chat/feedback`.
- **Pertanyaan Lanjutan (`suggested_questions`)**:
  - Menampilkan chip pertanyaan saran dari respons `ChatResponse` v1.1 (terutama berguna pada intent `greeting`, `help`, `clarification`, dan `tanya_sentimen`).
- **Indikator Peringatan & Rate Limit (`429`)**:
  - Menampilkan pesan `warnings` jika pencarian RAG mengalami degradasi (`keyword_fallback` / `no_match`).
  - Menampilkan estimasi detik tunggu (`retryAfterSeconds`) saat menerima respons `429`.

### C. Catatan Endpoint ABSA (`predict-aspect`, `predict-sentiment`, `summarize`)
- Sesuai konfirmasi tim AI, endpoint ABSA pada FastAPI & proxy backend (`POST /ai/predict-aspect`, `POST /ai/predict-sentiment`, dan `POST /ai/summarize`) hanya ditujukan untuk pengujian/evaluasi model dan pipeline internal, sehingga **tidak** ditampilkan sebagai menu halaman tersendiri di UI frontend.

### D. Perbaikan Keamanan & UX Halaman Login (`frontend/src/utils/api.js` & `frontend/src/pages/LoginPage.jsx`)
- Menghapus blok *bypass* pada `_mockLogin()` yang sebelumnya meloloskan kata sandi apa saja, serta menghapus *fallback* otomatis ke mock login saat `VITE_USE_MOCK=false` dan server backend mati (kini menampilkan pesan error bahwa server backend tidak dapat dihubungi).
- Mengosongkan nilai awal (`''`) kolom **Username** dan **Password** pada `LoginPage.jsx` agar form login tidak lagi terisi otomatis saat dibuka.

### E. Perbaikan Koordinat Resmi UMKM & Kompetitor pada Fitur Ekspansi Cabang & Benchmarking
- Sebelumnya koordinat **Bakso Lintang** masih menggunakan angka placeholder pusat kota Surabaya (`-7.2575, 112.7521` / `-7.2500, 112.7500`) dan `seedFromPackage.js` belum mengisi kolom `lat`, `lng`, serta `address` pada `staging.businesses`.
- Mengambil koordinat dan alamat resmi Google Maps berdasarkan `placeId` dataset (`ChIJHzk2Xk_71y0RP_-DtaUrqB8`):
  - **Bakso Lintang (Pusat)**: `lat: -7.3175289, lng: 112.722269` — *Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya, Jawa Timur 60232*.
  - Beserta 5 kompetitor resmi (*Bakso Mas Roy*, *Bakso Omen Again*, *Bakso Pratama*, *Bakso So'un & Mie Ayam "Mojopahit"*, dan *Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris*).
- Memperbarui `ExpansionService.js` (termasuk filter agar pin Bakso Lintang tidak terduplikasi sebagai pin kompetitor di titik yang sama), `seedFromPackage.js`, `001_seed_businesses.sql`, `ExpansionMap.jsx`, `expansionApi.js`, dan `mockData.js`.

### F. Optimasi Caching 2 Tingkat (Redis + PostgreSQL) untuk Penghematan Kuota Places API, Apify, & Gemini
- **Peta Utama (`getMapData`) & Geocode (`geocodeAddress`)**: Kini disimpan di Redis (6–24 jam) sekaligus di tabel PostgreSQL `public.ai_cache` (7–30 hari) sehingga tetap hemat kuota walau Redis/server di-restart, serta tidak lagi terhapus saat menambah/menghapus kandidat cabang.
- **Analisis Kandidat (`analyzeCandidate`)**: Membaca ulang daftar `nearby_competitors` dari Redis (24 jam) atau PostgreSQL `analytics.expansion_analyses` (7 hari) sebelum memanggil Google Places API. Saat pengguna klik ulang kandidat atau menggeser slider bobot (`WeightEditor`), skor langsung dihitung ulang di memori (`< 5 ms`, **0 kuota Places API**) dan melakukan `UPDATE` baris analisis tanpa menduplikasi data di database.
- **Scraping Apify & Rekomendasi AI (`scrapePlaceReviews` & `generateInsight`)**: Hasil scraping Apify di-cache per `placeId` selama 7 hari di `public.ai_cache`, dan `ai_recommendation` dibaca kembali dari `analytics.expansion_analyses` / Redis serta otomatis dimuat di `AiInsightPanel.jsx` saat kandidat dipilih (**0 kredit Apify & 0 token Gemini** untuk pembukaan berikutnya, kecuali pengguna menekan tombol **Buat Ulang** / `forceRefresh: true`).

### G. Penambahan Masa Berlaku (Expiration) pada JWT Refresh Token
- Sebelumnya pada `backend/src/utils/tokenManager.js`, hanya **Access Token** yang memiliki `expiresIn` (`ACCESS_TOKEN_AGE=900` / 15 menit), sedangkan **Refresh Token** ditandatangani tanpa klaim `exp` (berlaku tanpa batas waktu).
- Menambahkan konfigurasi `REFRESH_TOKEN_AGE=604800` (**7 hari** / `604800` detik) di `.env` dan `.env.example` serta memasang `expiresIn` pada `tokenManager.generateRefreshToken`.
- Menangani `TokenExpiredError` secara spesifik di `tokenManager.verifyRefreshToken` dan otomatis menghapus refresh token yang sudah kedaluwarsa dari tabel `authentications` pada `AuthController.putAuthentication` (`PUT /authentications`), sehingga frontend otomatis mengarahkan pengguna untuk login ulang saat sesi 7 hari habis.

---

## 4. Ringkasan Endpoint AI di Backend Saat Ini

| Method | Endpoint Backend | Target FastAPI (`gen-ai`) | Auth JWT | Deskripsi |
| :--- | :--- | :--- | :---: | :--- |
| `GET` | `/ai/ml-health` | `GET /health` | Tidak | Cek status service FastAPI & model ABSA yang dimuat |
| `GET` | `/ai/metrics` | `GET /metrics` | **Ya** | **(Baru)** Snapshot counter & latency layanan Gen-AI |
| `POST` | `/ai/insights` | Internal / Service | **Ya** | Ringkasan eksekutif & rekomendasi strategi dashboard |
| `POST` | `/ai/chat` | `POST /chat` | **Ya** | **(Diperbarui)** Chatbot RAG 7 intent (`3–2000` karakter) |
| `POST` | `/ai/chat/feedback` | `POST /chat/feedback` | **Ya** | **(Baru)** Simpan feedback 👍/👎 jawaban chatbot |
| `GET` | `/ai/chat/history` | PostgreSQL | **Ya** | Riwayat percakapan chatbot per pengguna |
| `POST` | `/ai/predict-aspect` | `POST /predict-aspect` | **Ya** | **(Diperbarui)** Prediksi 4 aspek ulasan tunggal + validasi |
| `POST` | `/ai/predict-sentiment` | `POST /predict-sentiment` | **Ya** | **(Diperbarui)** Prediksi 4 aspek + sentimen `overall` |
| `POST` | `/ai/summarize` | `POST /summarize` | **Ya** | **(Diperbarui)** Agregasi statistik aspek untuk batch ulasan |
