# Medallion Data Pipeline (`pipeline/`)

Pipeline ETL Python untuk memproses data ulasan Google Maps (**Raw → Staging → Analytics**) sesuai skema database di `backend/database/migrations/002_medallion_schema.sql`.

---

## 1. Alur Pipeline

1. **Raw (`pipeline/raw.py`)**
   - **`csv` (seed awal):** Mengimpor 7 file CSV Apify dari `APIFY_CSV_DIR` (`source = 'csv_import'`).
   - **`apify` (incremental bulanan):** Memanggil Apify Actor `compass/google-maps-reviews-scraper` (`source = 'apify_gmaps'`, `maxReviews = 100`, `reviewsSort = 'newest'`, `reviewsStartDate` otomatis diambil dari tanggal ulasan terbaru di DB).
   - **Privasi:** Field PII (`name`, `reviewerPhotoUrl`, `reviewerUrl`) dihapus sebelum disimpan ke `raw_payload`, dan `reviewerId` di-hash SHA-256 menjadi `reviewer_anon_id`.
   - Mencatat status batch (`running` → `success` / `failed`) di `raw.ingestion_runs` dan deduplikasi di `raw.raw_apify_reviews` via `(external_review_id, scraped_at)`.

2. **Staging (`pipeline/staging.py`)**
   - Upsert master tempat usaha ke `staging.businesses` (`is_main = TRUE` untuk `MAIN_PLACE_ID`).
   - Semi-cleaning teks ulasan (hapus `<br>`, unescape HTML, rapikan spasi), ekstraksi rating bintang, detailed rating, context, gambar, dan konversi tanggal ke WIB (`review_date`) ke `staging.reviews_cleaned`.

3. **Analytics (`pipeline/analytics.py`)**
   - Khusus bisnis utama (`is_main = TRUE`) dengan `cleaning_status = 'cleaned'`, menjalankan inferensi ABSA 4 aspek (`rasa`, `tempat`, `harga`, `pelayanan`) menggunakan `ModelRegistry` dari `gen-ai/src/predict.py` (`min_confidence = 0.7`).
   - Menyimpan hasil ke `analytics.review_absa_runs` dan `analytics.review_aspect_sentiments`.

4. **Refresh & Audit (`pipeline/refresh.py`)**
   - Menjalankan `REFRESH MATERIALIZED VIEW CONCURRENTLY` pada:
     - `analytics.mv_business_summary`
     - `analytics.mv_daily_aggregation`
     - `analytics.mv_daily_sentiment`
   - Mencatat log eksekusi ke `analytics.pipeline_runs`.

---

## 2. Prasyarat & Instalasi

1. **PostgreSQL 15+** berjalan dan database (`PGDATABASE`) sudah dibuat.
2. **Virtual environment `gen-ai/.venv`** sudah terpasang dependensi ML (`gen-ai/requirements.txt`). Tambahkan dependensi pipeline:
   ```bash
   pip install -r gen-ai/requirements.txt
   pip install -r pipeline/requirements.txt
   ```
   *(Atau menggunakan `uv pip install --python gen-ai/.venv/bin/python -r pipeline/requirements.txt`)*

---

## 3. Environment Variables

Pipeline otomatis membaca `.env` secara berurutan tanpa menimpa env yang sudah diset sistem (`override=False`):
1. `.env` (root repo)
2. `backend/.env`
3. `gen-ai/.env`

| Variabel | Wajib | Default | Keterangan |
| :--- | :---: | :--- | :--- |
| `PGHOST` | Ya | `localhost` | Host PostgreSQL |
| `PGPORT` | Ya | `5432` | Port PostgreSQL |
| `PGDATABASE` | Ya | `lintang_bakso_db` | Nama database |
| `PGUSER` | Ya | `lintang_admin` | User database |
| `PGPASSWORD` | Ya | `""` | Password database |
| `APIFY_API_TOKEN` / `APIFY_TOKEN` | Untuk `--source apify` | `""` | Token API Apify |
| `APIFY_ACTOR_ID` | Tidak | `compass/google-maps-reviews-scraper` | ID Actor Apify |
| `APIFY_MAX_REVIEWS` | Tidak | `100` | Default `--limit` batch Apify |
| `APIFY_CSV_DIR` | Tidak | `/home/abanggga/Projects/Dicoding_CP` | Direktori file CSV seed |
| `MAIN_PLACE_ID` | Tidak | `ChIJHzk2Xk_71y0RP_-DtaUrqB8` | Google Place ID Bakso Lintang |
| `ABSA_MIN_CONFIDENCE` | Tidak | `0.7` | Ambang confidence `predict.py` |
| `ABSA_MODEL_VERSION` | Tidak | `v1.0` | Versi model yang dicatat di Analytics |

---

## 4. Cara Menjalankan CLI

Jalankan seluruh perintah dari **root repository**:

```bash
# 1. Seed awal 7 file CSV Apify + jalankan migrasi DDL 002_medallion_schema.sql
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source csv --stage all --migrate

# 2. Batch incremental bulanan via Apify API (100 review terbaru setelah watermark DB)
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source apify --stage all --limit 100

# 3. Menjalankan stage tertentu saja
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source apify --stage raw --limit 100
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage staging
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage analytics --min-confidence 0.7
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage refresh
```

### Opsi CLI Lengkap

- `--source {csv,apify}` — Sumber data untuk stage Raw (wajib jika `--stage` adalah `all` atau `raw`).
- `--stage {all,raw,staging,analytics,refresh}` — Tahap yang dijalankan (default: `all`).
- `--csv-paths PATH [...]` — Override daftar file CSV untuk `--source csv`.
- `--limit INT` — Maksimum review per batch Apify (default: `100`).
- `--start-date YYYY-MM-DD` — Override tanggal mulai (`reviewsStartDate`) untuk Apify.
- `--min-confidence FLOAT` — Ambang confidence model ABSA (default: `0.7`).
- `--model-version STR` — Versi model yang dicatat di `analytics.review_absa_runs` & `analytics.pipeline_runs` (default: `v1.0`).
- `--migrate` — Jalankan `backend/database/migrations/002_medallion_schema.sql` sebelum pipeline.

### Output & Exit Code

- **Exit code `0`**: Pipeline sukses dan mencetak ringkasan JSON ke `stdout`, contoh:
  ```json
  {
    "stage": "all",
    "raw": { "run_id": "...", "place_id": "...", "start_date": "2026-11-08", "limit": 100, "seen": 12, "inserted": 12 },
    "staging": { "businesses": 9, "reviews_inserted": 12 },
    "analytics": { "absa_processed": 10 },
    "refreshed": true
  }
  ```
- **Exit code non-`0`**: Terjadi error (transaksi DB di-rollback dan status `'failed'` dicatat di `raw.ingestion_runs`).

---

## 5. Integrasi dengan Backend & Cron Job

### Tabel/View yang Dikonsumsi Backend
Backend Express (`backend/src/`) dapat membaca langsung dari layer berikut setelah pipeline selesai:
- **Compatibility views:** `public.businesses`, `public.reviews`
- **Analytical & Materialized Views:** `analytics.mv_business_summary`, `analytics.mv_daily_aggregation`, `analytics.mv_daily_sentiment`, `analytics.v_aspect_summary`, `analytics.v_absa_long`, `analytics.v_historical_reviews`
- **Audit / Last Refresh:** `analytics.pipeline_runs` (`finished_at`, `total_reviews`, `absa_reviews`, `status`)

### Contoh Cron Job Bulanan
Jalankan setiap tanggal 1 pukul 02:00 WIB:
```cron
0 2 1 * * cd /path/to/dicoding-asah-2026-capstone-project && gen-ai/.venv/bin/python -m pipeline.run_pipeline --source apify --stage all --limit 100 >> /var/log/lintang_pipeline.log 2>&1
```

### Memicu dari Backend Node.js (Opsional)
Jika backend ingin menyediakan endpoint sinkronisasi manual, disarankan menjalankan perintah di atas secara asinkron (`child_process.spawn`) dari root repo agar tidak memblokir event loop atau terkena HTTP timeout.

---

## 6. Pengujian

```bash
gen-ai/.venv/bin/python -m pytest pipeline/tests -v
```
