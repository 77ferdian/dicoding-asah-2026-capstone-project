# Backend — Lintang Bakso Review Analytics

REST API berbasis Express.js dan PostgreSQL untuk autentikasi, ulasan, benchmarking kompetitor, evaluasi ekspansi cabang, serta integrasi FastAPI/GenAI.

## Teknologi

- Node.js dan Express.js
- PostgreSQL melalui `pg`
- Redis (opsional; cache memiliki fallback tanpa Redis)
- JWT dan bcrypt
- Joi untuk validasi
- Integrasi Google Places, Apify, dan layanan LLM

## Struktur utama

- `src/server.js` — bootstrap Express dan registrasi route.
- `src/services/` — route/controller/service/repository per domain.
- `src/middlewares/` — autentikasi, CORS, pembatas laju, dan penanganan error.
- `src/utils/` — koneksi PostgreSQL, JWT, dan klien AI.
- `database/migrations/` — migrasi SQL.
- `database/scripts/` — migrasi dan seeding Node.js.
- `database/seeds/` — data seed SQL.

## Prasyarat

- Node.js 20 direkomendasikan.
- PostgreSQL.
- Redis lokal opsional.
- Layanan FastAPI/GenAI opsional untuk fitur yang membutuhkan layanan tersebut.

## Menjalankan lokal

1. Masuk ke direktori backend dan siapkan environment:

   ```bash
   cd backend
   npm ci
   cp .env.example .env
   ```

2. Buat database PostgreSQL, lalu sesuaikan sekurang-kurangnya `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `ACCESS_TOKEN_KEY`, dan `REFRESH_TOKEN_KEY` di `.env`.

3. Jalankan migrasi dan seeding:

   ```bash
   npm run migrate
   npm run seed:data
   ```

4. Jalankan API:

   ```bash
   npm run dev
   ```

API default tersedia di `http://localhost:5000`. Periksa status melalui `http://localhost:5000/health`.

## Variabel environment penting

| Variabel | Keterangan |
| --- | --- |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Koneksi PostgreSQL. |
| `PGSSL` | Set `true` untuk memaksa SSL PostgreSQL. |
| `ACCESS_TOKEN_KEY`, `REFRESH_TOKEN_KEY` | Kunci JWT; gunakan nilai rahasia yang kuat. |
| `ACCESS_TOKEN_AGE`, `REFRESH_TOKEN_AGE` | Masa berlaku token dalam detik. |
| `PORT` | Port API, default `5000`. |
| `CORS_ORIGIN` | Origin frontend yang diizinkan; beberapa origin dipisahkan koma. |
| `REDIS_SERVER`, `REDIS_PORT` | Redis cache; backend tetap berjalan jika Redis tidak tersedia. |
| `FASTAPI_ML_URL`, `FASTAPI_API_KEY` | Endpoint dan autentikasi layanan FastAPI/GenAI. |
| `GOOGLE_PLACES_API_KEY`, `APIFY_API_TOKEN` | Integrasi Google Places dan Apify. |
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Konfigurasi layanan LLM OpenAI-compatible. |

Pastikan `.env` tidak dikomit dan gunakan kredensial hasil penggantian nilai placeholder pada `.env.example`.

## Perintah

```bash
npm run dev        # jalankan dengan nodemon
npm start          # jalankan server Node langsung
npm run migrate    # jalankan migrasi database
npm run seed:data  # seed data dari paket dataset
```

## Route utama

- `/health` — health check.
- `/authentications` — login dan refresh autentikasi.
- `/users` — manajemen pengguna.
- `/reviews` — ulasan.
- `/competitors` — data dan perbandingan kompetitor.
- `/expansion` — evaluasi ekspansi cabang.
- `/ai` — integrasi fitur AI.
