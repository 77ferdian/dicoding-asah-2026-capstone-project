# Frontend — Lintang Bakso Review Analytics

Aplikasi SPA berbasis React 18 dan Vite untuk dashboard analitik sentimen ulasan, benchmarking kompetitor, dan evaluasi ekspansi cabang Lintang Bakso.

## Teknologi

- React 18 dan React Router 6
- Vite 5
- Tailwind CSS
- TanStack React Query dan Axios
- Recharts
- Google Maps dan Leaflet/React Leaflet
- Vitest dan Testing Library

## Struktur utama

- `src/pages/` — halaman login, dashboard, dan benchmarking.
- `src/features/expansion/` — pencarian kandidat, peta, perbandingan, skor, dan insight ekspansi.
- `src/components/` — komponen UI bersama, navigasi, chart, dan chat AI.
- `src/contexts/` — konteks tema dan bahasa.
- `src/utils/` — klien API dan pengelolaan token autentikasi.
- `src/data/mockData.js` — data mock untuk pengembangan frontend.
- `src/test/` dan `src/**/__tests__/` — konfigurasi serta pengujian unit/komponen.

## Prasyarat

- Node.js 20 direkomendasikan.
- Backend aktif di `http://localhost:5000` untuk mode tanpa mock.

## Menjalankan lokal

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Aplikasi tersedia di `http://localhost:5173`.

### Konfigurasi environment

Salinan `.env.example` berisi variabel berikut:

| Variabel | Keterangan |
| --- | --- |
| `VITE_API_URL` | Base URL backend, default `http://localhost:5000`. |
| `VITE_USE_MOCK` | `true` memakai data mock; `false` memakai backend. |
| `VITE_GOOGLE_MAPS_API_KEY` | API key Google Maps untuk peta ekspansi. |
| `VITE_STREAMLIT_URL` | URL dashboard Streamlit yang ditampilkan pada halaman Dashboard. |

Untuk pengembangan yang terhubung ke backend:

```dotenv
VITE_API_URL=http://localhost:5000
VITE_USE_MOCK=false
VITE_GOOGLE_MAPS_API_KEY=your_google_maps_api_key
VITE_STREAMLIT_URL=http://localhost:8501/?embed=true
```

Jika `VITE_USE_MOCK` tidak disetel, frontend juga menggunakan mode mock secara default. Ubah menjadi `false` untuk memakai API.

Variabel `VITE_*` ditanam saat proses build/development Vite dijalankan; restart server setelah mengubah `.env`.

## Perintah

```bash
npm run dev      # development server
npm run build    # production build ke dist/
npm run preview  # preview hasil build
npm test         # menjalankan Vitest
```

Halaman utama meliputi `/login`, `/` (dashboard), `/benchmarking`, dan `/expansion`.
