# Frontend — Lintang Bakso Review Analytics

Aplikasi Single Page Application (SPA) berbasis **React 18**, **Vite**, dan **Tailwind CSS** untuk dashboard analitik sentimen ulasan, komparasi kompetitor, serta evaluasi ekspansi cabang **Lintang Bakso**.

## Tech Stack

- **Framework & Build Tool:** React 18, Vite
- **Styling:** Tailwind CSS
- **Routing:** React Router v6
- **Data Fetching & State:** Axios, TanStack React Query, Context API (`ThemeContext`, `LocaleContext`)
- **Visualisasi & Peta:** Recharts, Google Maps (`@react-google-maps/api`)

## Struktur Folder (`src/`)

- `components/` — Komponen UI bersama yang dapat digunakan ulang lintas halaman (termasuk `ProtectedRoute`, layout, dan navigasi).
- `contexts/` — Pengelolaan *state* global menggunakan React Context API (`ThemeContext` untuk tema gelap/terang dan `LocaleContext` untuk bahasa).
- `data/` — Data statis dan *mock data* untuk pengembangan antarmuka saat mode `VITE_USE_MOCK` diaktifkan.
- `features/` — Modul fitur terisolasi berdasarkan domain, khususnya `features/expansion/` yang berisi `api/`, `hooks/`, `components/` (`ExpansionMap`, `CandidateSearch`, `WeightEditor`, `CompareTable`, `ScoreBreakdown`, `AiInsightPanel`), `pages/` (`ExpansionPage`), `utils/`, dan `__tests__/`.
- `hooks/` — *Custom hooks* React yang digunakan di berbagai komponen/halaman.
- `pages/` — Halaman utama aplikasi (`LoginPage`, `DashboardPage`, dan `BenchmarkingPage`).
- `test/` — Konfigurasi dan *setup* pengujian unit/komponen.
- `utils/` — Utilitas pendukung, termasuk instance `axios` (`api.js`) dengan *interceptor* token JWT dan mekanisme *refresh token* otomatis.

## Cara Menjalankan (Lokal)

```bash
npm install
npm run dev
```
