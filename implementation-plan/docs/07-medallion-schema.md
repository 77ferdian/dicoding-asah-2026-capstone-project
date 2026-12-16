# Dokumentasi Skema Database Medallion Architecture — Lintang Bakso

**Proyek:** Pemetaan Kepuasan Pelanggan, Analisis Sentimen ABSA, Chatbot AI, dan Penentuan Lokasi Ekspansi Cabang — Lintang Bakso  
**Tim:** A26-CS065 | Asah 2026  
**DBMS:** PostgreSQL 15+ (AWS RDS / Local PostgreSQL)  
**Database Name:** `lintang_bakso_db`

---

## 1. Gambaran Umum & Keputusan Arsitektur

Database ini menggunakan pola **Medallion Architecture (Raw → Staging → Analytics)** melalui pemisahan **PostgreSQL `SCHEMA`** di dalam satu database sebagai *Single Source of Truth* untuk backend Express, service AI Python (`gen-ai`), dan dashboard Streamlit (`dashboard_capstone`).

Keputusan desain yang disepakati pada skema ini:
1. **Model ABSA Berbasis `gen-ai/src/predict.py`:** Hanya diterapkan pada bisnis utama (`is_main = TRUE`) untuk 4 aspek (`rasa`, `tempat`, `harga`, `pelayanan`) dengan output label `positive`, `negative`, `not_mentioned`, atau `uncertain` (berdasarkan ambang `min_confidence`), disertai `confidence` dan `scores` JSONB per kelas. **Tidak ada model sentimen keseluruhan terpisah.**
2. **Tabel Terpadu Bisnis Utama & Kompetitor:** Data bisnis utama dan kompetitor disimpan dalam tabel yang sama di Raw (`raw.raw_apify_reviews`) dan Staging (`staging.businesses`, `staging.reviews_cleaned`) dengan pembeda flag `is_main`.
3. **Evaluasi Kompetitor Berbasis Bintang & AI Generative:** Kompetitor tidak diproses model ABSA. Pembandingan kompetitor menggunakan distribusi & rata-rata **rating bintang (`stars`)** serta ringkasan AI Generative (`pros`, `cons`, `dominant_keywords`) di `analytics.competitor_ai_summaries`.
4. **Anonimisasi Reviewer Berbasis ID:** Identitas personal reviewer (`name`, `reviewerPhotoUrl`, `reviewerUrl`) tidak disimpan; identitas reviewer direpresentasikan oleh `reviewer_anon_id` hasil hash satu arah dari `reviewerId`.
5. **Riwayat Chat AI Tersimpan:** Sesi dan histori tanya-jawab dari endpoint `POST /ai/chat` disimpan secara persisten di `public.ai_chat_sessions` dan `public.ai_chat_messages`.
6. **Persistensi Ekspansi Cabang:** Kandidat titik lokasi cabang baru dan seluruh komponen skor (`total_score`, `score_label`, `breakdown`, `aspect_gap`, `nearby_competitors`, `ai_recommendation`) disimpan di layer `analytics`.

```mermaid
flowchart LR
    A["Apify Scraper (88 Kolom)"] -->|"Strip PII + Hash reviewerId"| B1["raw.raw_apify_reviews"]
    G["Google Places API"] --> B2["raw.raw_google_places"]
    B1 -->|"Cleaning & Deduplikasi"| S1["staging.businesses (is_main)"]
    B1 -->|"Semi-Cleaning"| S2["staging.reviews_cleaned"]
    B2 -->|"Normalisasi Kompetitor"| S1

    S2 -->|"predict.py (is_main = TRUE)"| G1["analytics.review_absa_runs & review_aspect_sentiments"]
    S2 -->|"Gemini AI (Kompetitor)"| G2["analytics.competitor_ai_summaries"]
    S1 -->|"Google Places + Scoring"| G3["analytics.expansion_candidates & expansion_analyses"]

    G1 --> MV["analytics.mv_* & analytics.v_*"]
    S2 --> MV
    S1 --> MV

    MV --> ST["Dashboard Streamlit (dashboard_capstone)"]
    MV --> BE["Backend Express + public.ai_chat_*"]
    G3 --> BE
```

---

## 2. Pembagian Schema

| Schema | Peran | Karakteristik Data | Konsumen Utama |
| :--- | :--- | :--- | :--- |
| **`public`** | Operasional aplikasi & *compatibility views* | Autentikasi, cache LLM, riwayat chat AI, serta view kompatibilitas `businesses` & `reviews` | Backend Express API (`Auth`, `Users`, `AiService`, `ReviewsRepository`, `CompetitorsRepository`) |
| **`raw`** | *Raw / Landing Zone* | *Immutable / Append-only*, payload JSON mentah (tanpa PII nama/foto/URL reviewer) + log batch scraping | Pipeline ETL / Scraper Apify & Google Places |
| **`staging`** | *Semi-Cleaned & Normalized* | Data bersih, terdeduplikasi (`place_id`, `external_review_id`), tipe data terstruktur, reviewer teranonimkan | Pipeline `predict.py`, Analisis Bintang, AI Generative |
| **`analytics`** | *AI-Enriched & Analytics-Ready* | Prediksi ABSA `predict.py`, ringkasan kompetitor (`pros`/`cons`), analisis ekspansi lokasi, *Materialized Views* | Dashboard Streamlit (`dashboard_capstone`), Backend Express (`ExpansionService`) |

---

## 3. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    USERS ||--o{ AI_CHAT_SESSIONS : "memiliki sesi chat"
    AI_CHAT_SESSIONS ||--o{ AI_CHAT_MESSAGES : "berisi pesan"
    USERS ||--o{ EXPANSION_CANDIDATES : "menyimpan kandidat"
    EXPANSION_CANDIDATES ||--o{ EXPANSION_ANALYSES : "memiliki hasil analisis"

    INGESTION_RUNS ||--o{ RAW_APIFY_REVIEWS : "mencatat batch"
    INGESTION_RUNS ||--o{ RAW_GOOGLE_PLACES : "mencatat batch"

    RAW_APIFY_REVIEWS ||--o| REVIEWS_CLEANED : "dibersihkan menjadi"
    BUSINESSES ||--o{ REVIEWS_CLEANED : "memiliki ulasan"
    BUSINESSES ||--o{ COMPETITOR_AI_SUMMARIES : "memiliki ringkasan AI"

    REVIEWS_CLEANED ||--o{ REVIEW_ABSA_RUNS : "diproses predict.py"
    BUSINESSES ||--o{ REVIEW_ABSA_RUNS : "referensi bisnis"
    REVIEW_ABSA_RUNS ||--o{ REVIEW_ASPECT_SENTIMENTS : "memiliki 4 aspek"
    REVIEWS_CLEANED ||--o{ REVIEW_ASPECT_SENTIMENTS : "referensi langsung"

    USERS {
        varchar id PK
        varchar username UK
        varchar password
        varchar fullname
        timestamptz created_at
    }
    AUTHENTICATIONS {
        text token PK
    }
    AI_CACHE {
        serial id PK
        varchar cache_key UK
        jsonb response
        timestamptz expires_at
    }
    AI_CHAT_SESSIONS {
        uuid id PK
        varchar user_id FK
        varchar title
        timestamptz created_at
        timestamptz updated_at
    }
    AI_CHAT_MESSAGES {
        bigserial id PK
        uuid session_id FK
        varchar role
        text message_text
        varchar intent
        jsonb evidence
        timestamptz created_at
    }

    INGESTION_RUNS {
        uuid id PK
        varchar source
        varchar external_id
        int total_records
        varchar status
        timestamptz started_at
        timestamptz finished_at
    }
    RAW_APIFY_REVIEWS {
        bigserial id PK
        uuid ingestion_run_id FK
        varchar external_review_id
        varchar place_id
        varchar reviewer_anon_id
        timestamptz scraped_at
        jsonb raw_payload
    }
    RAW_GOOGLE_PLACES {
        bigserial id PK
        uuid ingestion_run_id FK
        varchar endpoint_type
        varchar place_id
        numeric query_lat
        numeric query_lng
        int radius_m
        jsonb raw_payload
    }

    BUSINESSES {
        serial id PK
        varchar place_id UK
        varchar name
        boolean is_main
        numeric rating
        int reviews_count
        numeric lat
        numeric lng
    }
    REVIEWS_CLEANED {
        bigserial id PK
        bigint raw_id FK
        int business_id FK
        varchar external_review_id UK
        varchar reviewer_anon_id
        smallint stars
        text clean_text
        boolean has_text
        date review_date
        varchar cleaning_status
    }

    REVIEW_ABSA_RUNS {
        bigserial id PK
        bigint staging_review_id FK
        int business_id FK
        varchar model_version
        numeric min_confidence
        boolean is_active
        text preprocessed_text
    }
    REVIEW_ASPECT_SENTIMENTS {
        bigserial id PK
        bigint absa_run_id FK
        bigint staging_review_id FK
        int business_id FK
        varchar aspect
        varchar label
        boolean is_mentioned
        varchar sentiment
        numeric confidence
        jsonb class_scores
    }
    COMPETITOR_AI_SUMMARIES {
        serial id PK
        int business_id FK
        jsonb pros
        jsonb cons
        jsonb dominant_keywords
        timestamptz expires_at
    }
    EXPANSION_CANDIDATES {
        serial id PK
        varchar user_id FK
        varchar label
        numeric lat
        numeric lng
        varchar status
    }
    EXPANSION_ANALYSES {
        serial id PK
        int candidate_id FK
        int radius_m
        int total_score
        varchar score_label
        jsonb breakdown
        jsonb aspect_gap
        jsonb nearby_competitors
        jsonb ai_recommendation
    }
```

---

## 4. Penjelasan Detail Tabel & Kolom

### A. Schema `public` (Operasional Aplikasi & Riwayat Chat)

#### 1. `public.users`
Menyimpan akun pengguna aplikasi.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `VARCHAR(50)` | `PRIMARY KEY` | ID unik prefix `'user-'` + 12 karakter hash |
| `username` | `VARCHAR(100)` | `UNIQUE NOT NULL` | Username login |
| `password` | `VARCHAR(255)` | `NOT NULL` | Password ter-hash (bcrypt) |
| `fullname` | `VARCHAR(255)` | `NOT NULL` | Nama lengkap pengguna |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu pembuatan akun |

#### 2. `public.authentications`
Menyimpan daftar *refresh token* JWT yang masih aktif.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `token` | `TEXT` | `PRIMARY KEY NOT NULL` | Refresh token JWT |

#### 3. `public.ai_cache`
Menyimpan cache respons Gemini AI (`POST /ai/insights` maupun respons RAG yang identik) agar pemanggilan ulang dengan parameter sama lebih cepat dan hemat kuota API.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | ID internal |
| `cache_key` | `VARCHAR(255)` | `UNIQUE NOT NULL` | MD5 hash parameter filter (`aspect`, `timeRange`, dll.) |
| `response` | `JSONB` | `NOT NULL` | JSON respons AI |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu cache dibuat |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Batas kedaluwarsa TTL |

#### 4. `public.ai_chat_sessions`
Menyimpan sesi percakapan chatbot (`POST /ai/chat`) per pengguna.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT uuid_generate_v4()` | ID sesi chat |
| `user_id` | `VARCHAR(50)` | `NOT NULL FK -> public.users(id)` | Pemilik sesi (`ON DELETE CASCADE`) |
| `title` | `VARCHAR(255)` | | Judul sesi (mis. potongan pertanyaan pertama) |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu sesi dibuat |
| `updated_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu pesan terakhir masuk |

#### 5. `public.ai_chat_messages`
Menyimpan riwayat pertanyaan pengguna (`ChatIn`) dan jawaban terstruktur dari chatbot (`ChatResponse` pada `gen-ai/api/schemas.py`).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID pesan |
| `session_id` | `UUID` | `NOT NULL FK -> public.ai_chat_sessions(id)` | Referensi sesi (`ON DELETE CASCADE`) |
| `role` | `VARCHAR(20)` | `NOT NULL CHECK (IN ('user','assistant'))` | Pengirim pesan |
| `message_text` | `TEXT` | `NOT NULL` | Teks pertanyaan user atau `answer` dari AI |
| `aspect` | `VARCHAR(20)` | `CHECK (IN ('rasa','harga','pelayanan','tempat'))` | Filter aspek opsional dari `ChatIn` |
| `time_range` | `VARCHAR(30)` | | Filter rentang waktu (`last_month`, `last_week`, `all`) |
| `intent` | `VARCHAR(40)` | `CHECK (IN ('tanya_sentimen','minta_saran_bisnis','analisis_kompetitor','di_luar_konteks'))` | Klasifikasi intent dari router AI |
| `evidence` | `JSONB` | `DEFAULT '[]'::jsonb` | Daftar kutipan ulasan pendukung (`evidence`) |
| `executive_summary` | `TEXT` | | Ringkasan eksekutif (jika ada) |
| `recommendations` | `JSONB` | `DEFAULT '[]'::jsonb` | Daftar `actionableRecommendations` |
| `statistik` | `JSONB` | | Cuplikan metrik statistik pendukung jawaban |
| `is_cached` | `BOOLEAN` | `DEFAULT FALSE` | Penanda apakah jawaban berasal dari cache |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu pesan dikirim |

---

### B. Schema `raw` (Raw / Landing Zone)

#### 6. `raw.ingestion_runs`
Log eksekusi pengambilan data (Apify, Google Places API, import CSV) untuk audit trail dan pelacakan batch.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | `PRIMARY KEY DEFAULT uuid_generate_v4()` | ID batch ingestion |
| `source` | `VARCHAR(50)` | `NOT NULL CHECK (IN ('apify_gmaps','google_places_api','csv_import'))` | Sumber data |
| `external_id` | `VARCHAR(150)` | | Run ID Apify Actor (jika berasal dari Apify) |
| `search_query` | `TEXT` | | Query/placeIds yang diambil |
| `total_records` | `INTEGER` | `DEFAULT 0` | Jumlah baris mentah yang masuk |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'running'` | `'running'`, `'success'`, `'failed'` |
| `error_message` | `TEXT` | | Pesan error bila gagal |
| `started_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu mulai |
| `finished_at` | `TIMESTAMPTZ` | | Waktu selesai |

#### 7. `raw.raw_apify_reviews`
Menyimpan data mentah Apify Google Maps (88 kolom) dalam `JSONB`. **Catatan privasi:** sebelum di-insert ke `raw_payload`, field PII reviewer (`name`, `reviewerPhotoUrl`, `reviewerUrl`) dihapus dan `reviewerId` di-hash menjadi `reviewer_anon_id`.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID internal baris mentah |
| `ingestion_run_id` | `UUID` | `FK -> raw.ingestion_runs(id)` | Referensi batch ingestion |
| `external_review_id` | `VARCHAR(150)` | `NOT NULL` | Kolom `reviewId` dari Apify |
| `place_id` | `VARCHAR(150)` | `NOT NULL` | Kolom `placeId` Google Maps dari Apify |
| `reviewer_anon_id` | `VARCHAR(64)` | | Hash SHA-256 dari `reviewerId` (anonimisasi sejak Raw) |
| `scraped_at` | `TIMESTAMPTZ` | | Kolom `scrapedAt` dari Apify |
| `raw_payload` | `JSONB` | `NOT NULL` | Payload mentah Apify tanpa field PII reviewer |
| `ingested_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu masuk ke database |

- **Unique Constraint:** `uq_raw_apify_review (external_review_id, scraped_at)` — mencegah duplikasi pada batch scrape yang sama.

#### 8. `raw.raw_google_places`
Menyimpan respons JSON mentah dari Google Places API (`searchText`, `nearbySearch`, `placeDetails`) untuk fitur ekspansi cabang.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID internal |
| `ingestion_run_id` | `UUID` | `FK -> raw.ingestion_runs(id)` | Referensi batch API call |
| `endpoint_type` | `VARCHAR(50)` | `NOT NULL` | `'searchText'`, `'nearbySearch'`, atau `'placeDetails'` |
| `query_text` | `TEXT` | | Teks pencarian (mis. `'bakso'` atau alamat kandidat) |
| `query_lat` | `NUMERIC(10,7)` | | Latitude pusat pencarian |
| `query_lng` | `NUMERIC(10,7)` | | Longitude pusat pencarian |
| `radius_m` | `INTEGER` | | Radius pencarian (meter) |
| `place_id` | `VARCHAR(150)` | | Place ID hasil utama (jika ada) |
| `raw_payload` | `JSONB` | `NOT NULL` | Respons JSON mentah Google Places API |
| `fetched_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu pemanggilan API |

---

### C. Schema `staging` (Semi-Cleaned, Terpadu & Teranonimkan)

#### 9. `staging.businesses`
Master entitas usaha kuliner (**Bakso Lintang** dan seluruh **Kompetitor**) dalam satu tabel terpadu.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | ID internal bisnis |
| `place_id` | `VARCHAR(150)` | `UNIQUE NOT NULL` | Google Place ID (kunci deduplikasi Apify & Places API) |
| `cid` | `BIGINT` | | Google Maps CID |
| `business_profile_id` | `BIGINT` | | ID profil bisnis |
| `name` | `VARCHAR(255)` | `NOT NULL` | Nama usaha (`title` Apify / `displayName` Places API) |
| `category_name` | `VARCHAR(100)` | | Kategori utama (`categoryName`) |
| `categories` | `TEXT[]` | | Array kategori (`categories/0`, `categories/1`, dst.) |
| `is_main` | `BOOLEAN` | `DEFAULT FALSE` | `TRUE` = Bakso Lintang (bisnis utama), `FALSE` = Kompetitor |
| `rating` | `NUMERIC(3,1)` | | Rating agregat tempat (`totalScore` Apify, bukan kolom `rating` yang kosong) |
| `reviews_count` | `INTEGER` | `DEFAULT 0` | Jumlah ulasan pada Google Maps (`reviewsCount`) |
| `lat` | `NUMERIC(10,7)` | | Latitude (`location/lat`) |
| `lng` | `NUMERIC(10,7)` | | Longitude (`location/lng`) |
| `address` | `TEXT` | | Alamat lengkap |
| `street` | `TEXT` | | Nama jalan |
| `neighborhood` | `VARCHAR(150)` | | Area / kecamatan |
| `city` | `VARCHAR(100)` | | Kota |
| `state` | `VARCHAR(100)` | | Provinsi |
| `postal_code` | `VARCHAR(20)` | | Kode pos |
| `country_code` | `VARCHAR(10)` | | Kode negara |
| `image_url` | `TEXT` | | Foto utama lokasi |
| `gmaps_url` | `TEXT` | | URL Google Maps |
| `permanently_closed` | `BOOLEAN` | `DEFAULT FALSE` | Status tutup permanen |
| `temporarily_closed` | `BOOLEAN` | `DEFAULT FALSE` | Status tutup sementara |
| `source` | `VARCHAR(30)` | `DEFAULT 'apify'` | `'apify'`, `'google_places'`, `'manual'` |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu dibuat |
| `updated_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu terakhir diperbarui |

#### 10. `staging.reviews_cleaned`
Tabel ulasan terpadu hasil *semi-cleaning* untuk bisnis utama maupun kompetitor. Identitas reviewer sepenuhnya anonim (`reviewer_anon_id`).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID internal ulasan bersih |
| `raw_id` | `BIGINT` | `FK -> raw.raw_apify_reviews(id)` | Lineage ke Raw (`ON DELETE SET NULL`) |
| `business_id` | `INTEGER` | `NOT NULL FK -> staging.businesses(id)` | Referensi ke bisnis (`ON DELETE CASCADE`) |
| `external_review_id` | `VARCHAR(150)` | `UNIQUE NOT NULL` | `reviewId` dari Apify (anti-duplikasi) |
| `reviewer_anon_id` | `VARCHAR(64)` | | ID anonim hasil hash SHA-256 dari `reviewerId` (tanpa nama/foto/URL) |
| `is_local_guide` | `BOOLEAN` | `DEFAULT FALSE` | Status Local Guide (`isLocalGuide`) |
| `reviewer_total_reviews` | `INTEGER` | `DEFAULT 0` | Jumlah ulasan reviewer (`reviewerNumberOfReviews`) |
| `stars` | `SMALLINT` | `CHECK (stars BETWEEN 1 AND 5)` | Rating bintang 1–5 (`stars`) — dipakai untuk evaluasi kompetitor & metrik deskriptif |
| `likes_count` | `INTEGER` | `DEFAULT 0` | Jumlah likes ulasan (`likesCount`) |
| `rating_makanan` | `NUMERIC(2,1)` | | Sub-rating Makanan (`reviewDetailedRating/Makanan`) |
| `rating_layanan` | `NUMERIC(2,1)` | | Sub-rating Layanan (`reviewDetailedRating/Layanan`) |
| `rating_suasana` | `NUMERIC(2,1)` | | Sub-rating Suasana (`reviewDetailedRating/Suasana`) |
| `original_text` | `TEXT` | | Teks ulasan sebelum cleaning (`text`) |
| `translated_text` | `TEXT` | | Teks terjemahan (`textTranslated`) |
| `clean_text` | `TEXT` | | Teks hasil *semi-cleaning* (tag `<br>`, spasi ganda, dsb. dibersihkan) |
| `has_text` | `BOOLEAN` | `GENERATED ALWAYS AS (...) STORED` | Otomatis `TRUE` bila `clean_text` tidak kosong (`Text Coverage`) |
| `language` | `VARCHAR(20)` | | Bahasa terdeteksi (`language`) |
| `original_language` | `VARCHAR(20)` | | Bahasa asli (`originalLanguage`) |
| `review_context` | `JSONB` | `DEFAULT '{}'::jsonb` | Ringkasan kolom `reviewContext/*` yang non-null |
| `review_image_urls` | `TEXT[]` | | Gabungan kolom `reviewImageUrls/0..16` yang non-null |
| `owner_response_text` | `TEXT` | | Balasan pemilik usaha (`responseFromOwnerText`) |
| `review_url` | `TEXT` | | Link ulasan (`reviewUrl`) |
| `published_at` | `TIMESTAMPTZ` | | Waktu publikasi asli (`publishedAtDate`) |
| `review_date` | `DATE` | | Tanggal kalender lokal (WIB) |
| `cleaning_status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'cleaned'` | `'cleaned'`, `'no_text'`, `'rejected'` |
| `cleaned_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu proses semi-cleaning |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu record dibuat |

---

### D. Schema `analytics` (Output `predict.py`, AI Summary & Ekspansi Lokasi)

#### 11. `analytics.review_absa_runs`
Header proses preprocessing & inferensi model ABSA dari `gen-ai/src/predict.py` (khusus ulasan `is_main = TRUE` dengan `cleaning_status = 'cleaned'`).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID run ABSA per ulasan |
| `staging_review_id` | `BIGINT` | `NOT NULL FK -> staging.reviews_cleaned(id)` | Referensi ulasan bersih (`ON DELETE CASCADE`) |
| `business_id` | `INTEGER` | `NOT NULL FK -> staging.businesses(id)` | Referensi bisnis utama |
| `model_version` | `VARCHAR(50)` | `NOT NULL DEFAULT 'v1.0'` | Versi model ABSA (`model_meta.json`) |
| `min_confidence` | `NUMERIC(4,3)` | | Ambang `min_confidence` saat `predict.py` dijalankan (`NULL` jika tidak diset) |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Versi prediksi aktif untuk dashboard (maksimal 1 aktif per ulasan) |
| `preprocessed_text` | `TEXT` | | Teks hasil `TextPreprocessor.preprocess()` (`clean_text` dari `predict.py`) |
| `processed_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu inferensi dijalankan |

- **Unique Constraints:**
  - `uq_analytics_absa_run (staging_review_id, model_version)`
  - `uq_analytics_absa_one_active (staging_review_id) WHERE is_active = TRUE`

#### 12. `analytics.review_aspect_sentiments`
Menyimpan output langsung `ModelRegistry.analyze_many()` dari `gen-ai/src/predict.py` dalam format *long* (1 baris per `(ulasan, aspek)`).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID internal |
| `absa_run_id` | `BIGINT` | `NOT NULL FK -> analytics.review_absa_runs(id)` | Referensi run ABSA (`ON DELETE CASCADE`) |
| `staging_review_id` | `BIGINT` | `NOT NULL FK -> staging.reviews_cleaned(id)` | Referensi langsung ulasan bersih |
| `business_id` | `INTEGER` | `NOT NULL FK -> staging.businesses(id)` | Referensi langsung bisnis |
| `aspect` | `VARCHAR(20)` | `NOT NULL CHECK (IN ('rasa','harga','pelayanan','tempat'))` | Nama aspek |
| `label` | `VARCHAR(20)` | `NOT NULL CHECK (IN ('positive','negative','not_mentioned','uncertain'))` | Label asli keluaran `predict.py` |
| `is_mentioned` | `BOOLEAN` | `GENERATED ALWAYS AS (label <> 'not_mentioned') STORED` | Otomatis `TRUE` untuk `positive`, `negative`, dan `uncertain` |
| `sentiment` | `VARCHAR(20)` | `GENERATED ALWAYS AS (CASE WHEN label IN ('positive','negative') THEN label ELSE NULL END) STORED` | Otomatis `'positive'`, `'negative'`, atau `NULL` (untuk `not_mentioned`/`uncertain`) |
| `confidence` | `NUMERIC(6,4)` | `NOT NULL` | Nilai `confidence` dari `predict.py` (0.0000 – 1.0000) |
| `class_scores` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Nilai `scores` per kelas dari `predict.py`, mis. `{"positive": 0.91, "negative": 0.04, "not_mentioned": 0.05}` |

- **Unique Constraint:** `uq_analytics_review_aspect (absa_run_id, aspect)`.

#### 13. `analytics.competitor_ai_summaries`
Menyimpan ringkasan kompetitor hasil AI Generative sesuai kontrak `GET /competitors/benchmarking` di `analytics-endpoints.md` (tanpa model ABSA).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | ID internal |
| `business_id` | `INTEGER` | `NOT NULL FK -> staging.businesses(id)` | Referensi ke kompetitor (`is_main = FALSE`) |
| `sample_size` | `INTEGER` | `NOT NULL DEFAULT 0` | Jumlah sampel ulasan bersih kompetitor (mis. 100 review terbaru) |
| `pros` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Daftar kelebihan kompetitor |
| `cons` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Daftar kekurangan kompetitor |
| `dominant_keywords` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Daftar kata kunci dominan dari ulasan kompetitor |
| `summary_text` | `TEXT` | | Ringkasan naratif singkat daya saing kompetitor |
| `model_name` | `VARCHAR(80)` | | Model LLM yang digunakan |
| `generated_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu ringkasan dibuat |
| `expires_at` | `TIMESTAMPTZ` | | Waktu kedaluwarsa untuk regenerasi berkala |

#### 14. `analytics.expansion_candidates`
Daftar kandidat titik lokasi cabang baru (persisten di DB menggantikan `candidatesStore` in-memory di `ExpansionService.js`).

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | ID kandidat lokasi |
| `user_id` | `VARCHAR(50)` | `FK -> public.users(id)` | User pembuat kandidat (`ON DELETE SET NULL`) |
| `label` | `VARCHAR(255)` | `NOT NULL` | Label/alamat kandidat |
| `place_id` | `VARCHAR(150)` | | Google Place ID hasil geocoding |
| `lat` | `NUMERIC(10,7)` | `NOT NULL` | Latitude kandidat |
| `lng` | `NUMERIC(10,7)` | `NOT NULL` | Longitude kandidat |
| `status` | `VARCHAR(30)` | `DEFAULT 'saved'` | `'saved'`, `'analyzed'`, `'archived'` |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu kandidat disimpan |

#### 15. `analytics.expansion_analyses`
Menyimpan output lengkap `analyzeCandidate()` dan `generateInsight()` dari `ExpansionService.js` beserta metrik tambahan untuk filtering.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` | `PRIMARY KEY` | ID hasil analisis |
| `candidate_id` | `INTEGER` | `NOT NULL FK -> analytics.expansion_candidates(id)` | Referensi kandidat (`ON DELETE CASCADE`) |
| `radius_m` | `INTEGER` | `NOT NULL DEFAULT 1000` | Radius pencarian kompetitor (meter) |
| `total_score` | `SMALLINT` | `NOT NULL CHECK (total_score BETWEEN 0 AND 100)` | Skor total kelayakan lokasi dari `ExpansionService.js` |
| `score_label` | `VARCHAR(50)` | `NOT NULL` | `'Sangat Potensial'`, `'Potensial'`, `'Perlu Pertimbangan'`, `'Kurang Disarankan'` |
| `breakdown` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | 5 komponen bobot (`demand`, `competitorPressure`, `accessibility`, `demographicMatch`, `marketGap`) |
| `aspect_gap` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Perbandingan gap aspek (`ours` vs `competitors`) |
| `competitor_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Jumlah kompetitor dalam radius |
| `avg_competitor_rating` | `NUMERIC(3,2)` | | Rata-rata rating bintang kompetitor sekitar |
| `nearest_competitor_m` | `INTEGER` | | Jarak ke kompetitor terdekat (meter) |
| `nearby_competitors` | `JSONB` | `DEFAULT '[]'::jsonb` | Daftar kompetitor terdekat (`placeId`, `name`, `rating`, `reviewCount`, `distanceM`) |
| `ai_recommendation` | `JSONB` | | Output `generateInsight()` (`summary`, `opportunities`, `risks`, `fieldVerification`, `fallback`) |
| `analyzed_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Waktu analisis dilakukan |

#### 16. `analytics.pipeline_runs`
Mencatat log refresh pipeline (`lastRefreshedAt`) dan ringkasan audit kualitas data untuk dashboard Streamlit dan API `/reviews/summary`.

| Kolom | Tipe Data | Constraint | Keterangan |
| :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | `PRIMARY KEY` | ID run |
| `pipeline_name` | `VARCHAR(80)` | `NOT NULL` | Nama pipeline (mis. `'medallion_absa_refresh'`) |
| `model_version` | `VARCHAR(50)` | | Versi model ABSA aktif |
| `total_reviews` | `INTEGER` | | Total ulasan di Staging saat refresh |
| `absa_reviews` | `INTEGER` | | Total ulasan dengan hasil ABSA aktif |
| `quality_summary` | `JSONB` | `DEFAULT '{}'::jsonb` | Ringkasan audit kualitas data |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'success'` | `'success'` atau `'failed'` |
| `finished_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | Timestamp `last_refresh` |

---

## 5. Matriks Relasi Antar Tabel

| Relasi (Parent → Child) | Kardinalitas | Foreign Key | On Delete | Penjelasan |
| :--- | :---: | :--- | :--- | :--- |
| `public.users` → `public.ai_chat_sessions` | `1 : N` | `user_id` | `CASCADE` | Satu user memiliki banyak sesi riwayat chatbot. |
| `public.ai_chat_sessions` → `public.ai_chat_messages` | `1 : N` | `session_id` | `CASCADE` | Satu sesi berisi urutan pesan user dan balasan asisten AI. |
| `public.users` → `analytics.expansion_candidates` | `1 : N` | `user_id` | `SET NULL` | User menyimpan kandidat lokasi cabang baru. |
| `analytics.expansion_candidates` → `analytics.expansion_analyses` | `1 : N` | `candidate_id` | `CASCADE` | Satu kandidat dapat dianalisis ulang pada waktu/radius berbeda. |
| `raw.ingestion_runs` → `raw.raw_apify_reviews` | `1 : N` | `ingestion_run_id` | `SET NULL` | Batch log scraping membawahi baris mentah Apify. |
| `raw.ingestion_runs` → `raw.raw_google_places` | `1 : N` | `ingestion_run_id` | `SET NULL` | Batch log API membawahi respons mentah Google Places. |
| `raw.raw_apify_reviews` → `staging.reviews_cleaned` | `1 : 0..1` | `raw_id` | `SET NULL` | Lineage baris mentah Apify ke ulasan terstruktur di Staging. |
| `staging.businesses` → `staging.reviews_cleaned` | `1 : N` | `business_id` | `CASCADE` | Satu bisnis (utama/kompetitor) memiliki banyak ulasan bersih. |
| `staging.businesses` → `analytics.competitor_ai_summaries` | `1 : N` | `business_id` | `CASCADE` | Kompetitor memiliki histori ringkasan AI Generative (`pros`, `cons`). |
| `staging.reviews_cleaned` → `analytics.review_absa_runs` | `1 : N` | `staging_review_id` | `CASCADE` | Satu ulasan utama bisa memiliki riwayat beberapa `model_version` ABSA. |
| `analytics.review_absa_runs` → `analytics.review_aspect_sentiments` | `1 : 4` | `absa_run_id` | `CASCADE` | Satu run ABSA menghasilkan tepat 4 baris aspek (`rasa`, `harga`, `pelayanan`, `tempat`). |

---

## 6. Pemetaan 88 Kolom Data Apify ke Medallion Layer

| Kelompok Kolom Apify | Non-Null (dari 1800) | Tujuan Layer | Perlakuan |
| :--- | :---: | :--- | :--- |
| Seluruh kolom non-PII (85 kolom) | — | **Raw** (`raw_payload`) | Disimpan utuh dalam `JSONB` |
| `name`, `reviewerPhotoUrl`, `reviewerUrl` (PII) | 1800 | **Dihapus sebelum Raw** | Tidak disimpan demi privasi |
| `reviewerId` | 1800 | **Raw & Staging** (`reviewer_anon_id`) | Di-hash SHA-256 sebelum masuk DB |
| `placeId`, `cid`, `businessProfileId`, `title`, `categoryName`, `categories/0..1`, `totalScore`, `reviewsCount`, `location/lat`, `location/lng`, `address`, `street`, `neighborhood`, `city`, `state`, `postalCode`, `countryCode`, `imageUrl`, `url`, `permanentlyClosed`, `temporarilyClosed` | 1800 | **Staging** (`staging.businesses`) | `title` → `name`, `totalScore` → `rating` |
| `reviewId`, `isLocalGuide`, `reviewerNumberOfReviews`, `stars`, `likesCount`, `publishedAtDate`, `language`, `originalLanguage`, `reviewUrl` | 1294–1800 | **Staging** (`staging.reviews_cleaned`) | Identitas ulasan, rating bintang, & tanggal |
| `text`, `textTranslated`, `responseFromOwnerText` | 1293, 68, 4 | **Staging** (`staging.reviews_cleaned`) | `original_text`, `translated_text`, dan `clean_text` |
| `reviewDetailedRating/Makanan`, `.../Layanan`, `.../Suasana` | 980–991 | **Staging** (`staging.reviews_cleaned`) | `rating_makanan`, `rating_layanan`, `rating_suasana` |
| `reviewContext/*` (17 kolom) | 1–478 | **Staging** (`review_context JSONB`) | Hanya key non-null yang disimpan ke JSONB |
| `reviewImageUrls/0` s.d. `reviewImageUrls/16` (17 kolom) | 1–452 | **Staging** (`review_image_urls TEXT[]`) | Dipadatkan menjadi satu array |
| `hotelStars`, `price`, `rating`, `responseFromOwnerDate`, `visitedIn` | **0** | **Diabaikan di Staging** | Kolom kosong; tetap terdokumentasi di Raw `raw_payload` jika tidak null |

---

## 7. Materialized Views & Analytical Views

### A. Materialized Views (`analytics.mv_*`)
1. **`analytics.mv_business_summary`**: Ringkasan per bisnis berbasis **bintang** (`average_stars`, `star_1_count` s.d. `star_5_count`, `positive_star_count` untuk `stars >= 4`, `positive_star_percentage`), `total_reviews`, `reviews_with_text`, `reviews_without_text`, `text_coverage_percent`, `reviews_with_absa`, `earliest_review`, `latest_review`, dan `active_review_years`. Menggantikan `business_summary.csv`, `business_comparison.csv`, dan menjadi sumber metrik kompetitor.
2. **`analytics.mv_daily_aggregation`**: Volume ulasan, `stars_sum`, `stars_count`, dan distribusi bintang harian per bisnis (`review_date_key`).
3. **`analytics.mv_daily_sentiment`**: Agregasi harian keluaran `predict.py` per aspek (`mentioned_reviews`, `not_mentioned_reviews`, `positive_reviews`, `negative_reviews`, `uncertain_reviews`, `average_confidence`).

### B. Views Analitik (`analytics.v_*`) untuk `dashboard_capstone`
* **`analytics.v_monthly_aggregation`** & **`analytics.v_yearly_aggregation`**: Agregasi bulanan/tahunan (termasuk *weighted average* `average_stars`) dari `analytics.mv_daily_aggregation`.
* **`analytics.v_aspect_summary`**: Ringkasan keseluruhan 4 aspek untuk bisnis utama (`positive_reviews`, `negative_reviews`, `not_mentioned_reviews`, `uncertain_reviews`, `average_confidence`).
* **`analytics.v_monthly_sentiment`** & **`analytics.v_yearly_sentiment`**: Tren bulanan dan tahunan per aspek.
* **`analytics.v_classification_status`**: Distribusi label keluaran `predict.py` (`positive`, `negative`, `uncertain`) per aspek untuk ulasan yang menyebut aspek terkait.
* **`analytics.v_absa_long`**: Format long `(review, aspect)` siap pakai untuk drill-down dan halaman penelusuran ulasan (`'Positif'`, `'Negatif'`, `'Tidak dibahas'`, `'Belum terklasifikasi'`).
* **`analytics.v_historical_reviews`**: Seluruh ulasan (utama & kompetitor) lengkap dengan `stars`, `has_text`, `has_absa`, dan pemecahan tanggal (`review_year`, `review_month`, `review_day`).

### C. Compatibility Views (`public.*`) untuk Backend Express
* **`public.businesses`**: Mengarahkan `SELECT ... FROM businesses` ke `staging.businesses`.
* **`public.reviews`**: Menggabungkan `staging.reviews_cleaned` dengan pivot 4 aspek (`aspect_rasa`, `aspect_harga`, `aspect_pelayanan`, `aspect_tempat`) dan `reviewer_anon_id AS reviewer`.
  - **Catatan penting:** Kolom `sentiment` pada view ini diturunkan hanya sebagai helper kompatibilitas mundur bagi query lama (`ReviewsRepository.js` / `AiService.js`): untuk bisnis utama (`is_main = TRUE`) diturunkan dari agregasi 4 aspek, sedangkan untuk kompetitor (`is_main = FALSE`) bernilai `NULL` (karena kompetitor dievaluasi lewat **rating bintang** pada `analytics.mv_business_summary` + ringkasan AI pada `analytics.competitor_ai_summaries`).

---

## 8. Skrip SQL Lengkap

```sql
-- ============================================================
-- LINTANG BAKSO DB - Medallion Architecture Schema Migration
-- Tim A26-CS065 | Asah 2026
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

-- ============================================================
-- 1. OPERATIONAL LAYER (schema: public)
-- ============================================================
CREATE TABLE IF NOT EXISTS public.users (
  id         VARCHAR(50)  PRIMARY KEY DEFAULT 'user-' || substr(md5(random()::text), 1, 12),
  username   VARCHAR(100) UNIQUE NOT NULL,
  password   VARCHAR(255) NOT NULL,
  fullname   VARCHAR(255) NOT NULL,
  created_at TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.authentications (
  token TEXT NOT NULL PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS public.ai_cache (
  id         SERIAL       PRIMARY KEY,
  cache_key  VARCHAR(255) UNIQUE NOT NULL,
  response   JSONB        NOT NULL,
  created_at TIMESTAMPTZ  DEFAULT NOW(),
  expires_at TIMESTAMPTZ  NOT NULL
);

CREATE TABLE IF NOT EXISTS public.ai_chat_sessions (
  id         UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id    VARCHAR(50)  NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  title      VARCHAR(255),
  created_at TIMESTAMPTZ  DEFAULT NOW(),
  updated_at TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.ai_chat_messages (
  id                BIGSERIAL   PRIMARY KEY,
  session_id        UUID        NOT NULL REFERENCES public.ai_chat_sessions(id) ON DELETE CASCADE,
  role              VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),
  message_text      TEXT        NOT NULL,
  aspect            VARCHAR(20) CHECK (aspect IN ('rasa', 'harga', 'pelayanan', 'tempat')),
  time_range        VARCHAR(30),
  intent            VARCHAR(40) CHECK (intent IN ('tanya_sentimen', 'minta_saran_bisnis', 'analisis_kompetitor', 'di_luar_konteks')),
  evidence          JSONB       DEFAULT '[]'::jsonb,
  executive_summary TEXT,
  recommendations   JSONB       DEFAULT '[]'::jsonb,
  statistik         JSONB,
  is_cached         BOOLEAN     DEFAULT FALSE,
  created_at        TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_cache_expires       ON public.ai_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user     ON public.ai_chat_sessions(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session  ON public.ai_chat_messages(session_id, created_at ASC);

-- ============================================================
-- 2. RAW LAYER (Raw Scraping & API Landing Zone)
-- ============================================================
CREATE TABLE IF NOT EXISTS raw.ingestion_runs (
  id            UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
  source        VARCHAR(50)  NOT NULL CHECK (source IN ('apify_gmaps', 'google_places_api', 'csv_import')),
  external_id   VARCHAR(150),
  search_query  TEXT,
  total_records INTEGER      DEFAULT 0,
  status        VARCHAR(30)  NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'success', 'failed')),
  error_message TEXT,
  started_at    TIMESTAMPTZ  DEFAULT NOW(),
  finished_at   TIMESTAMPTZ
);

-- Catatan privasi: hapus field PII (name, reviewerPhotoUrl, reviewerUrl) sebelum insert ke raw_payload.
CREATE TABLE IF NOT EXISTS raw.raw_apify_reviews (
  id                 BIGSERIAL    PRIMARY KEY,
  ingestion_run_id   UUID         REFERENCES raw.ingestion_runs(id) ON DELETE SET NULL,
  external_review_id VARCHAR(150) NOT NULL,
  place_id           VARCHAR(150) NOT NULL,
  reviewer_anon_id   VARCHAR(64),
  scraped_at         TIMESTAMPTZ,
  raw_payload        JSONB        NOT NULL,
  ingested_at        TIMESTAMPTZ  DEFAULT NOW(),
  CONSTRAINT uq_raw_apify_review UNIQUE (external_review_id, scraped_at)
);

CREATE TABLE IF NOT EXISTS raw.raw_google_places (
  id               BIGSERIAL    PRIMARY KEY,
  ingestion_run_id UUID         REFERENCES raw.ingestion_runs(id) ON DELETE SET NULL,
  endpoint_type    VARCHAR(50)  NOT NULL,
  query_text       TEXT,
  query_lat        NUMERIC(10,7),
  query_lng        NUMERIC(10,7),
  radius_m         INTEGER,
  place_id         VARCHAR(150),
  raw_payload      JSONB        NOT NULL,
  fetched_at       TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_raw_apify_place_id  ON raw.raw_apify_reviews(place_id);
CREATE INDEX IF NOT EXISTS idx_raw_apify_review_id ON raw.raw_apify_reviews(external_review_id);
CREATE INDEX IF NOT EXISTS idx_raw_places_place_id ON raw.raw_google_places(place_id);

-- ============================================================
-- 3. STAGING LAYER (Semi-Cleaned, Terpadu & Teranonimkan)
-- ============================================================
CREATE TABLE IF NOT EXISTS staging.businesses (
  id                  SERIAL       PRIMARY KEY,
  place_id            VARCHAR(150) UNIQUE NOT NULL,
  cid                 BIGINT,
  business_profile_id BIGINT,
  name                VARCHAR(255) NOT NULL,
  category_name       VARCHAR(100),
  categories          TEXT[],
  is_main             BOOLEAN      DEFAULT FALSE,
  rating              NUMERIC(3,1),
  reviews_count       INTEGER      DEFAULT 0,
  lat                 NUMERIC(10,7),
  lng                 NUMERIC(10,7),
  address             TEXT,
  street              TEXT,
  neighborhood        VARCHAR(150),
  city                VARCHAR(100),
  state               VARCHAR(100),
  postal_code         VARCHAR(20),
  country_code        VARCHAR(10),
  image_url           TEXT,
  gmaps_url           TEXT,
  permanently_closed  BOOLEAN      DEFAULT FALSE,
  temporarily_closed  BOOLEAN      DEFAULT FALSE,
  source              VARCHAR(30)  DEFAULT 'apify',
  created_at          TIMESTAMPTZ  DEFAULT NOW(),
  updated_at          TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS staging.reviews_cleaned (
  id                     BIGSERIAL    PRIMARY KEY,
  raw_id              BIGINT       REFERENCES raw.raw_apify_reviews(id) ON DELETE SET NULL,
  business_id            INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  external_review_id     VARCHAR(150) UNIQUE NOT NULL,
  reviewer_anon_id       VARCHAR(64),
  is_local_guide         BOOLEAN      DEFAULT FALSE,
  reviewer_total_reviews INTEGER      DEFAULT 0,
  stars                  SMALLINT     CHECK (stars BETWEEN 1 AND 5),
  likes_count            INTEGER      DEFAULT 0,
  rating_makanan         NUMERIC(2,1),
  rating_layanan         NUMERIC(2,1),
  rating_suasana         NUMERIC(2,1),
  original_text          TEXT,
  translated_text        TEXT,
  clean_text             TEXT,
  has_text               BOOLEAN      GENERATED ALWAYS AS (
                           clean_text IS NOT NULL AND length(trim(clean_text)) > 0
                         ) STORED,
  language               VARCHAR(20),
  original_language      VARCHAR(20),
  review_context         JSONB        DEFAULT '{}'::jsonb,
  review_image_urls      TEXT[],
  owner_response_text    TEXT,
  review_url             TEXT,
  published_at           TIMESTAMPTZ,
  review_date            DATE,
  cleaning_status        VARCHAR(20)  NOT NULL DEFAULT 'cleaned'
                           CHECK (cleaning_status IN ('cleaned', 'no_text', 'rejected')),
  cleaned_at             TIMESTAMPTZ  DEFAULT NOW(),
  created_at             TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_staging_biz_is_main     ON staging.businesses(is_main);
CREATE INDEX IF NOT EXISTS idx_staging_rev_business_id ON staging.reviews_cleaned(business_id);
CREATE INDEX IF NOT EXISTS idx_staging_rev_date        ON staging.reviews_cleaned(review_date);
CREATE INDEX IF NOT EXISTS idx_staging_rev_status      ON staging.reviews_cleaned(cleaning_status);
CREATE INDEX IF NOT EXISTS idx_staging_rev_stars       ON staging.reviews_cleaned(stars);
CREATE INDEX IF NOT EXISTS idx_staging_rev_has_text    ON staging.reviews_cleaned(business_id, has_text);

-- ============================================================
-- 4. ANALYTICS LAYER (Output predict.py, AI Summary & Ekspansi Lokasi)
-- ============================================================
CREATE TABLE IF NOT EXISTS analytics.review_absa_runs (
  id                BIGSERIAL    PRIMARY KEY,
  staging_review_id  BIGINT       NOT NULL REFERENCES staging.reviews_cleaned(id) ON DELETE CASCADE,
  business_id       INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  model_version     VARCHAR(50)  NOT NULL DEFAULT 'v1.0',
  min_confidence    NUMERIC(4,3),
  is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
  preprocessed_text TEXT,
  processed_at      TIMESTAMPTZ  DEFAULT NOW(),
  CONSTRAINT uq_analytics_absa_run UNIQUE (staging_review_id, model_version)
);

CREATE TABLE IF NOT EXISTS analytics.review_aspect_sentiments (
  id               BIGSERIAL    PRIMARY KEY,
  absa_run_id      BIGINT       NOT NULL REFERENCES analytics.review_absa_runs(id) ON DELETE CASCADE,
  staging_review_id BIGINT       NOT NULL REFERENCES staging.reviews_cleaned(id) ON DELETE CASCADE,
  business_id      INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  aspect           VARCHAR(20)  NOT NULL CHECK (aspect IN ('rasa', 'harga', 'pelayanan', 'tempat')),
  label            VARCHAR(20)  NOT NULL CHECK (label IN ('positive', 'negative', 'not_mentioned', 'uncertain')),
  is_mentioned     BOOLEAN      GENERATED ALWAYS AS (label <> 'not_mentioned') STORED,
  sentiment        VARCHAR(20)  GENERATED ALWAYS AS (
                     CASE WHEN label IN ('positive', 'negative') THEN label ELSE NULL END
                   ) STORED,
  confidence       NUMERIC(6,4) NOT NULL,
  class_scores     JSONB        NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT uq_analytics_review_aspect UNIQUE (absa_run_id, aspect)
);

CREATE TABLE IF NOT EXISTS analytics.competitor_ai_summaries (
  id                SERIAL       PRIMARY KEY,
  business_id       INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  sample_size       INTEGER      NOT NULL DEFAULT 0,
  pros              JSONB        NOT NULL DEFAULT '[]'::jsonb,
  cons              JSONB        NOT NULL DEFAULT '[]'::jsonb,
  dominant_keywords JSONB        NOT NULL DEFAULT '[]'::jsonb,
  summary_text      TEXT,
  model_name        VARCHAR(80),
  generated_at      TIMESTAMPTZ  DEFAULT NOW(),
  expires_at        TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS analytics.expansion_candidates (
  id         SERIAL        PRIMARY KEY,
  user_id    VARCHAR(50)   REFERENCES public.users(id) ON DELETE SET NULL,
  label      VARCHAR(255)  NOT NULL,
  place_id   VARCHAR(150),
  lat        NUMERIC(10,7) NOT NULL,
  lng        NUMERIC(10,7) NOT NULL,
  status     VARCHAR(30)   DEFAULT 'saved' CHECK (status IN ('saved', 'analyzed', 'archived')),
  created_at TIMESTAMPTZ   DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS analytics.expansion_analyses (
  id                    SERIAL       PRIMARY KEY,
  candidate_id          INTEGER      NOT NULL REFERENCES analytics.expansion_candidates(id) ON DELETE CASCADE,
  radius_m              INTEGER      NOT NULL DEFAULT 1000,
  total_score           SMALLINT     NOT NULL CHECK (total_score BETWEEN 0 AND 100),
  score_label           VARCHAR(50)  NOT NULL,
  breakdown             JSONB        NOT NULL DEFAULT '[]'::jsonb,
  aspect_gap            JSONB        NOT NULL DEFAULT '[]'::jsonb,
  competitor_count      INTEGER      NOT NULL DEFAULT 0,
  avg_competitor_rating NUMERIC(3,2),
  nearest_competitor_m  INTEGER,
  nearby_competitors    JSONB        DEFAULT '[]'::jsonb,
  ai_recommendation     JSONB,
  analyzed_at           TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS analytics.pipeline_runs (
  id              BIGSERIAL    PRIMARY KEY,
  pipeline_name   VARCHAR(80)  NOT NULL,
  model_version   VARCHAR(50),
  total_reviews   INTEGER,
  absa_reviews    INTEGER,
  quality_summary JSONB        DEFAULT '{}'::jsonb,
  status          VARCHAR(20)  NOT NULL DEFAULT 'success' CHECK (status IN ('success', 'failed')),
  finished_at     TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analytics_absa_active         ON analytics.review_absa_runs(business_id) WHERE is_active = TRUE;
CREATE UNIQUE INDEX IF NOT EXISTS uq_analytics_absa_one_active ON analytics.review_absa_runs(staging_review_id) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_analytics_asp_aspect          ON analytics.review_aspect_sentiments(aspect, label);
CREATE INDEX IF NOT EXISTS idx_analytics_asp_review          ON analytics.review_aspect_sentiments(staging_review_id);
CREATE INDEX IF NOT EXISTS idx_analytics_asp_business        ON analytics.review_aspect_sentiments(business_id, aspect);
CREATE INDEX IF NOT EXISTS idx_analytics_comp_sum_biz        ON analytics.competitor_ai_summaries(business_id, generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_analytics_exp_analyses_cand   ON analytics.expansion_analyses(candidate_id, analyzed_at DESC);

-- ============================================================
-- 5. MATERIALIZED VIEWS & ANALYTICAL VIEWS (schema: analytics)
-- ============================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_business_summary AS
SELECT
  b.id AS business_id,
  b.place_id,
  b.name AS business_title,
  b.is_main,
  CASE WHEN b.is_main THEN 'main' ELSE 'competitor' END AS business_role,
  b.rating,
  b.lat,
  b.lng,
  b.address,
  COUNT(r.id)::int AS total_reviews,
  COUNT(r.id) FILTER (WHERE r.has_text)::int AS reviews_with_text,
  COUNT(r.id) FILTER (WHERE NOT r.has_text)::int AS reviews_without_text,
  ROUND((COUNT(r.id) FILTER (WHERE r.has_text)::numeric / NULLIF(COUNT(r.id), 0)) * 100, 2) AS text_coverage_percent,
  COUNT(ar.id)::int AS reviews_with_absa,
  ROUND(AVG(r.stars), 4) AS average_stars,
  COUNT(r.id) FILTER (WHERE r.stars = 5)::int AS star_5_count,
  COUNT(r.id) FILTER (WHERE r.stars = 4)::int AS star_4_count,
  COUNT(r.id) FILTER (WHERE r.stars = 3)::int AS star_3_count,
  COUNT(r.id) FILTER (WHERE r.stars = 2)::int AS star_2_count,
  COUNT(r.id) FILTER (WHERE r.stars = 1)::int AS star_1_count,
  ROUND((COUNT(r.id) FILTER (WHERE r.stars >= 4)::numeric / NULLIF(COUNT(r.stars), 0)) * 100, 1) AS positive_star_percentage,
  MIN(r.review_date) AS earliest_review,
  MAX(r.review_date) AS latest_review,
  COUNT(DISTINCT EXTRACT(YEAR FROM r.review_date))::int AS active_review_years
FROM staging.businesses b
LEFT JOIN staging.reviews_cleaned r ON r.business_id = b.id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
GROUP BY b.id;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_biz_summary_id ON analytics.mv_business_summary(business_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_daily_aggregation AS
SELECT
  b.id AS business_id,
  b.name AS business_title,
  b.is_main,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  EXTRACT(MONTH FROM r.review_date)::int AS review_month,
  EXTRACT(DAY FROM r.review_date)::int AS review_day,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  r.review_date AS review_date_key,
  COUNT(r.id)::int AS total_reviews,
  COUNT(r.id) FILTER (WHERE r.has_text)::int AS reviews_with_text,
  COUNT(r.id) FILTER (WHERE NOT r.has_text)::int AS reviews_without_text,
  COUNT(ar.id)::int AS reviews_with_absa,
  SUM(r.stars)::bigint AS stars_sum,
  COUNT(r.stars)::int AS stars_count,
  ROUND(AVG(r.stars), 4) AS average_stars
FROM staging.reviews_cleaned r
JOIN staging.businesses b ON b.id = r.business_id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
WHERE r.review_date IS NOT NULL
GROUP BY b.id, b.name, b.is_main, r.review_date;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_daily_agg_pk ON analytics.mv_daily_aggregation(business_id, review_date_key);

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_daily_sentiment AS
SELECT
  ar.business_id,
  r.review_date AS period,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  asp.aspect,
  COUNT(DISTINCT ar.staging_review_id)::int AS total_absa_reviews,
  COUNT(*) FILTER (WHERE asp.is_mentioned)::int AS mentioned_reviews,
  COUNT(*) FILTER (WHERE NOT asp.is_mentioned)::int AS not_mentioned_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'positive')::int AS positive_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'negative')::int AS negative_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'uncertain')::int AS unclassified_reviews,
  AVG(asp.confidence) AS average_confidence
FROM analytics.review_absa_runs ar
JOIN staging.reviews_cleaned r ON r.id = ar.staging_review_id
JOIN analytics.review_aspect_sentiments asp ON asp.absa_run_id = ar.id
WHERE ar.is_active = TRUE AND r.review_date IS NOT NULL
GROUP BY ar.business_id, r.review_date, asp.aspect;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_daily_sent_pk ON analytics.mv_daily_sentiment(business_id, period, aspect);

CREATE OR REPLACE VIEW analytics.v_monthly_aggregation AS
SELECT
  business_id,
  business_title,
  is_main,
  review_year,
  review_month,
  year_month,
  SUM(total_reviews)::int AS total_reviews,
  SUM(reviews_with_text)::int AS reviews_with_text,
  SUM(reviews_without_text)::int AS reviews_without_text,
  SUM(reviews_with_absa)::int AS reviews_with_absa,
  ROUND(SUM(stars_sum)::numeric / NULLIF(SUM(stars_count), 0), 4) AS average_stars
FROM analytics.mv_daily_aggregation
GROUP BY business_id, business_title, is_main, review_year, review_month, year_month;

CREATE OR REPLACE VIEW analytics.v_yearly_aggregation AS
SELECT
  business_id,
  business_title,
  CASE WHEN is_main THEN 'main' ELSE 'competitor' END AS business_role,
  review_year,
  SUM(total_reviews)::int AS total_reviews,
  SUM(reviews_with_text)::int AS reviews_with_text,
  SUM(reviews_without_text)::int AS reviews_without_text,
  SUM(reviews_with_absa)::int AS reviews_with_absa,
  ROUND(SUM(stars_sum)::numeric / NULLIF(SUM(stars_count), 0), 4) AS average_stars
FROM analytics.mv_daily_aggregation
GROUP BY business_id, business_title, is_main, review_year;

CREATE OR REPLACE VIEW analytics.v_aspect_summary AS
SELECT
  asp.aspect,
  COUNT(*)::int AS total_reviews,
  COUNT(*) FILTER (WHERE asp.is_mentioned)::int AS mentioned_reviews,
  COUNT(*) FILTER (WHERE NOT asp.is_mentioned)::int AS not_mentioned_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'positive')::int AS positive_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'negative')::int AS negative_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'uncertain')::int AS unclassified_reviews,
  AVG(asp.confidence) AS average_confidence
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.businesses b ON b.id = asp.business_id AND b.is_main = TRUE
GROUP BY asp.aspect;

CREATE OR REPLACE VIEW analytics.v_yearly_sentiment AS
SELECT
  ds.review_year,
  ds.aspect,
  SUM(ds.mentioned_reviews)::int AS mentioned_reviews,
  SUM(ds.positive_reviews)::int AS positive_reviews,
  SUM(ds.negative_reviews)::int AS negative_reviews,
  SUM(ds.unclassified_reviews)::int AS unclassified_reviews
FROM analytics.mv_daily_sentiment ds
JOIN staging.businesses b ON b.id = ds.business_id AND b.is_main = TRUE
GROUP BY ds.review_year, ds.aspect;

CREATE OR REPLACE VIEW analytics.v_monthly_sentiment AS
SELECT
  ds.year_month,
  ds.aspect,
  SUM(ds.mentioned_reviews)::int AS mentioned_reviews,
  SUM(ds.positive_reviews)::int AS positive_reviews,
  SUM(ds.negative_reviews)::int AS negative_reviews,
  SUM(ds.unclassified_reviews)::int AS unclassified_reviews
FROM analytics.mv_daily_sentiment ds
JOIN staging.businesses b ON b.id = ds.business_id AND b.is_main = TRUE
GROUP BY ds.year_month, ds.aspect;

CREATE OR REPLACE VIEW analytics.v_classification_status AS
SELECT
  asp.aspect,
  asp.label AS classification_status,
  COUNT(*)::int AS review_count
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.businesses b ON b.id = asp.business_id AND b.is_main = TRUE
WHERE asp.is_mentioned = TRUE
GROUP BY asp.aspect, asp.label;

CREATE OR REPLACE VIEW analytics.v_absa_long AS
SELECT
  r.external_review_id AS "reviewId",
  r.review_date AS date,
  to_char(r.review_date, 'YYYY-MM-DD') AS date_key,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  r.stars,
  COALESCE(r.clean_text, r.original_text, '') AS review_text_clean,
  asp.aspect,
  CASE asp.label
    WHEN 'not_mentioned' THEN 'Tidak dibahas'
    WHEN 'positive'      THEN 'Positif'
    WHEN 'negative'      THEN 'Negatif'
    ELSE 'Belum terklasifikasi'
  END AS result,
  asp.confidence,
  asp.label AS status
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.reviews_cleaned r ON r.id = asp.staging_review_id
JOIN staging.businesses b ON b.id = r.business_id AND b.is_main = TRUE;

CREATE OR REPLACE VIEW analytics.v_historical_reviews AS
SELECT
  b.place_id AS "placeId",
  r.external_review_id AS "reviewId",
  b.name AS business_title,
  b.is_main,
  COALESCE(r.clean_text, r.original_text) AS review_text,
  COALESCE(r.clean_text, r.original_text, '') AS review_text_clean,
  r.review_date AS date,
  to_char(r.review_date, 'YYYY-MM-DD') AS date_key,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  EXTRACT(MONTH FROM r.review_date)::int AS review_month,
  EXTRACT(DAY FROM r.review_date)::int AS review_day,
  r.stars,
  r.has_text,
  (ar.id IS NOT NULL) AS has_absa
FROM staging.reviews_cleaned r
JOIN staging.businesses b ON b.id = r.business_id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE;

-- ============================================================
-- 6. COMPATIBILITY VIEWS UNTUK BACKEND EXPRESS (schema: public)
-- ============================================================
CREATE OR REPLACE VIEW public.businesses AS
SELECT
  id, name, is_main, rating, lat, lng, address, created_at
FROM staging.businesses;

CREATE OR REPLACE VIEW public.reviews AS
SELECT
  r.id,
  r.business_id,
  COALESCE(r.clean_text, r.original_text, '') AS review_text,
  r.reviewer_anon_id AS reviewer,
  r.review_date,
  r.stars,
  -- Helper kompatibilitas mundur hanya untuk bisnis utama (diturunkan dari 4 aspek ABSA, bukan model terpisah).
  -- Untuk kompetitor (b.is_main = FALSE), bernilai NULL karena evaluasi kompetitor memakai stars & competitor_ai_summaries.
  CASE
    WHEN b.is_main = FALSE THEN NULL
    WHEN COUNT(*) FILTER (WHERE asp.sentiment = 'positive') > 0
     AND COUNT(*) FILTER (WHERE asp.sentiment = 'negative') = 0 THEN 'positive'
    WHEN COUNT(*) FILTER (WHERE asp.sentiment = 'negative') > 0
     AND COUNT(*) FILTER (WHERE asp.sentiment = 'positive') = 0 THEN 'negative'
    ELSE NULL
  END AS sentiment,
  MAX(asp.sentiment) FILTER (WHERE asp.aspect = 'rasa')      AS aspect_rasa,
  MAX(asp.sentiment) FILTER (WHERE asp.aspect = 'harga')     AS aspect_harga,
  MAX(asp.sentiment) FILTER (WHERE asp.aspect = 'pelayanan') AS aspect_pelayanan,
  MAX(asp.sentiment) FILTER (WHERE asp.aspect = 'tempat')    AS aspect_tempat,
  r.created_at
FROM staging.reviews_cleaned r
JOIN staging.businesses b ON b.id = r.business_id
LEFT JOIN analytics.review_absa_runs ar
  ON ar.staging_review_id = r.id AND ar.is_active = TRUE
LEFT JOIN analytics.review_aspect_sentiments asp
  ON asp.absa_run_id = ar.id
WHERE r.has_text = TRUE
GROUP BY r.id, b.is_main;
```

---

## 9. Prosedur Refresh Setelah Pipeline ETL / `predict.py`

Setiap kali proses *scraping* → *semi-cleaning* → *inferensi ABSA (`predict.py`)* selesai dijalankan, eksekusi perintah berikut untuk memperbarui *Materialized Views* dan mencatat waktu *last refresh*:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_business_summary;
REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_daily_aggregation;
REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_daily_sentiment;

INSERT INTO analytics.pipeline_runs (pipeline_name, model_version, total_reviews, absa_reviews, status)
SELECT
  'medallion_absa_refresh',
  'v1.0',
  (SELECT COUNT(*) FROM staging.reviews_cleaned),
  (SELECT COUNT(*) FROM analytics.review_absa_runs WHERE is_active = TRUE),
  'success';
```
