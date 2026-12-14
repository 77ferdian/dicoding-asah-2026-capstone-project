# Medallion Data Pipeline (`pipeline/`)

Pipeline ETL Python untuk memproses data ulasan Google Maps (**Bronze → Silver → Gold**) sesuai skema database di `backend/database/migrations/002_medallion_schema.sql`.

---

## 1. Alur Pipeline

1. **Bronze (`pipeline/bronze.py`)**
   - **`csv` (seed awal):** Mengimpor 7 file CSV Apify dari `APIFY_CSV_DIR` (`source = 'csv_import'`).
   - **`apify` (incremental bulanan):** Memanggil Apify Actor `compass/google-maps-reviews-scraper` (`source = 'apify_gmaps'`, `maxReviews = 100`, `reviewsSort = 'newest'`, `reviewsStartDate` otomatis diambil dari tanggal ulasan terbaru di DB).
   - **Privasi:** Field PII (`name`, `reviewerPhotoUrl`, `reviewerUrl`) dihapus sebelum disimpan ke `raw_payload`, dan `reviewerId` di-hash SHA-256 menjadi `reviewer_anon_id`.
   - Mencatat status batch (`running` → `success` / `failed`) di `bronze.ingestion_runs` dan deduplikasi di `bronze.raw_apify_reviews` via `(external_review_id, scraped_at)`.

2. **Silver (`pipeline/silver.py`)**
   - Upsert master tempat usaha ke `silver.businesses` (`is_main = TRUE` untuk `MAIN_PLACE_ID`).
   - Semi-cleaning teks ulasan (hapus `<br>`, unescape HTML, rapikan spasi), ekstraksi rating bintang, detailed rating, context, gambar, dan konversi tanggal ke WIB (`review_date`) ke `silver.reviews_cleaned`.

3. **Gold (`pipeline/gold.py`)**
   - Khusus bisnis utama (`is_main = TRUE`) dengan `cleaning_status = 'cleaned'`, menjalankan inferensi ABSA 4 aspek (`rasa`, `tempat`, `harga`, `pelayanan`) menggunakan `ModelRegistry` dari `gen-ai/src/predict.py` (`min_confidence = 0.7`).
   - Menyimpan hasil ke `gold.review_absa_runs` dan `gold.review_aspect_sentiments`.

4. **Refresh & Audit (`pipeline/refresh.py`)**
   - Menjalankan `REFRESH MATERIALIZED VIEW CONCURRENTLY` pada:
     - `gold.mv_business_summary`
     - `gold.mv_daily_aggregation`
     - `gold.mv_daily_sentiment`
   - Mencatat log eksekusi ke `gold.pipeline_runs`.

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
| `ABSA_MODEL_VERSION` | Tidak | `v1.0` | Versi model yang dicatat di Gold |

---

## 4. Cara Menjalankan CLI

Jalankan seluruh perintah dari **root repository**:

```bash
# 1. Seed awal 7 file CSV Apify + jalankan migrasi DDL 002_medallion_schema.sql
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source csv --stage all --migrate

# 2. Batch incremental bulanan via Apify API (100 review terbaru setelah watermark DB)
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source apify --stage all --limit 100

# 3. Menjalankan stage tertentu saja
gen-ai/.venv/bin/python -m pipeline.run_pipeline --source apify --stage bronze --limit 100
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage silver
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage gold --min-confidence 0.7
gen-ai/.venv/bin/python -m pipeline.run_pipeline --stage refresh
```

### Opsi CLI Lengkap

- `--source {csv,apify}` — Sumber data untuk stage Bronze (wajib jika `--stage` adalah `all` atau `bronze`).
- `--stage {all,bronze,silver,gold,refresh}` — Tahap yang dijalankan (default: `all`).
- `--csv-paths PATH [...]` — Override daftar file CSV untuk `--source csv`.
- `--limit INT` — Maksimum review per batch Apify (default: `100`).
- `--start-date YYYY-MM-DD` — Override tanggal mulai (`reviewsStartDate`) untuk Apify.
- `--min-confidence FLOAT` — Ambang confidence model ABSA (default: `0.7`).
- `--model-version STR` — Versi model yang dicatat di `gold.review_absa_runs` & `gold.pipeline_runs` (default: `v1.0`).
- `--migrate` — Jalankan `backend/database/migrations/002_medallion_schema.sql` sebelum pipeline.

### Output & Exit Code

- **Exit code `0`**: Pipeline sukses dan mencetak ringkasan JSON ke `stdout`, contoh:
  ```json
  {
    "stage": "all",
    "bronze": { "run_id": "...", "place_id": "...", "start_date": "2026-11-08", "limit": 100, "seen": 12, "inserted": 12 },
    "silver": { "businesses": 9, "reviews_inserted": 12 },
    "gold": { "absa_processed": 10 },
    "refreshed": true
  }
  ```
- **Exit code non-`0`**: Terjadi error (transaksi DB di-rollback dan status `'failed'` dicatat di `bronze.ingestion_runs`).

---

## 5. Integrasi dengan Backend & Cron Job

### Tabel/View yang Dikonsumsi Backend
Backend Express (`backend/src/`) dapat membaca langsung dari layer berikut setelah pipeline selesai:
- **Compatibility views:** `public.businesses`, `public.reviews`
- **Analytical & Materialized Views:** `gold.mv_business_summary`, `gold.mv_daily_aggregation`, `gold.mv_daily_sentiment`, `gold.v_aspect_summary`, `gold.v_absa_long`, `gold.v_historical_reviews`
- **Audit / Last Refresh:** `gold.pipeline_runs` (`finished_at`, `total_reviews`, `absa_reviews`, `status`)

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
