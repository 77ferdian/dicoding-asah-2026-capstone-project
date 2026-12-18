# Backend — Lintang Bakso Review Analytics

Layanan REST API berbasis **Express.js** dan **PostgreSQL** (arsitektur Medallion) yang menangani autentikasi, manajemen ulasan, komparasi kompetitor, evaluasi ekspansi cabang, serta integrasi ke layanan AI/ML (FastAPI & Gemini).

## Tech Stack

- **Runtime & Framework:** Node.js, Express.js
- **Database & Cache:** PostgreSQL (`pg`), Redis
- **Autentikasi & Validasi:** JWT (`jsonwebtoken`), `bcrypt`, `joi`
- **Integrasi Eksternal:** Apify Client (`apify-client`), Google Places API (New), Gemini / OpenAI-compatible client

## Struktur Folder

### `database/`
- `migrations/` — Berkas SQL migrasi skema tabel utama dan arsitektur *medallion* (`001_init_schema.sql`, `002_medallion_schema.sql`).
- `scripts/` — Skrip Node.js untuk menjalankan migrasi (`runMigrations.js`) dan *seeding* dataset (`seedFromPackage.js`).
- `seeds/` — Data awal SQL untuk bisnis utama dan kompetitor (`001_seed_businesses.sql`).

### `src/`
- `exceptions/` — Kelas galat khusus (`ClientError`, `InvariantError`, `NotFoundError`, `AuthorizationError`) untuk penanganan error terstruktur.
- `middlewares/` — *Middleware* Express, seperti `errorHandler.js` (pemetaan galat ke kode status HTTP), autentikasi JWT, dan `rateLimiter.js` (pembatasan laju permintaan API).
- `services/` — Logika bisnis yang dipecah per domain (`auth`/`authentications`, `users`, `reviews`, `competitors`, `expansion`, `ai`, `cache`), umumnya terdiri dari *routes*, *controller*, *service*, *repository*, dan *validator*.
- `utils/` — Utilitas pendukung seperti koneksi *pool* PostgreSQL (`dbPool.js`), manajemen token JWT (`tokenManager.js`), dan klien AI (`geminiClient.js`).

## Cara Menjalankan (Lokal)

```bash
npm install
npm run dev
```
