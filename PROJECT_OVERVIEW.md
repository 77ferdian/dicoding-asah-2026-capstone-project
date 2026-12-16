# Lintang Bakso — AI Analytics & Branch Expansion Platform

**Tim Capstone:** A26-CS065 | **Program:** Asah 2026 (Dicoding × GoTo)  
**Mitra UMKM:** Lintang Bakso (Surabaya, Jawa Timur)

---

## 1. Gambaran Umum Proyek
Platform analitik berbasis web dan AI untuk membantu pemilik UMKM **Lintang Bakso** dalam:
1. **Memetakan Kepuasan Pelanggan**: Menganalisis sentimen ulasan Google Maps pada 4 aspek utama (**Rasa**, **Harga**, **Pelayanan**, **Tempat**) menggunakan model NLP/ABSA.
2. **Benchmarking Kompetitor**: Membandingkan performa Lintang Bakso terhadap 3–5 kompetitor selevel (jumlah ulasan, distribusi rating, kata kunci dominan, serta ringkasan kelebihan & kekurangan berbasis Generative AI).
3. **Rekomendasi Ekspansi Cabang**: Menilai kelayakan lokasi kandidat cabang baru secara *ad-hoc* menggunakan peta interaktif Google Maps, Google Places API (New), dan scraping ulasan Apify.

---

## 2. Arsitektur Sistem

```text
[ Frontend React SPA (Vite + Tailwind) ]  (port 5173)
       ├── DashboardPage.jsx  ──(iframe)──► [ Streamlit Dashboard ] (port 8501)
       ├── BenchmarkingPage.jsx
       └── ExpansionPage.jsx (Google Maps)
                 │
                 │ HTTP REST API (JSON + Bearer JWT)
                 ▼
[ Backend Express.js (Node.js) ]          (port 5000)
       ├── Auth & Users (JWT, Bcrypt, Joi)
       ├── Reviews & Competitors
       ├── Expansion (Google Places API New + Apify)
       └── AI Bridge ─────────────────────► [ FastAPI ML & GenAI (gen-ai/) ] (port 8000)
                 │
                 ▼
[ PostgreSQL (Medallion: raw → staging → analytics) ]
```

---

## 3. Struktur Direktori Utama

- **`frontend/`**: Aplikasi React.js (Vite, Tailwind CSS, `@tanstack/react-query`, `@react-google-maps/api`, Recharts).
  - `src/pages/LoginPage.jsx` — Halaman login.
  - `src/pages/DashboardPage.jsx` — Embed dashboard analitik Streamlit via `<iframe>`.
  - `src/pages/BenchmarkingPage.jsx` — Perbandingan performa kompetitor.
  - `src/features/expansion/` — Fitur ekspansi cabang lengkap dengan peta Google Maps (`ExpansionMap.jsx`), pencarian alamat, bobot skor (`WeightEditor.jsx`), tabel perbandingan, dan AI insight.
- **`backend/`**: REST API Express.js.
  - `src/services/users/` & `src/services/authentications/` — Registrasi, login, refresh token, logout (JWT + `bcrypt` + `Joi`).
  - `src/services/reviews/` & `src/services/competitors/` — Ringkasan sentimen & benchmarking kompetitor.
  - `src/services/expansion/` — Integrasi Google Places API (New) & Apify Client (`Xb8osYTtOjlsgI6k9`).
  - `src/services/ai/` — Integrasi Gemini API (`ai_cache`) dan proxy ke layanan FastAPI (`gen-ai/`).
  - `database/migrations/` & `database/seeds/` — Skema awal PostgreSQL.
- **`gen-ai/`**: Layanan Python FastAPI untuk inferensi model ABSA 4 aspek (`rasa.joblib`, `harga.joblib`, `pelayanan.joblib`, `tempat.joblib`) dan modul `generative/`.
- **`streamlit-dashboard/dashboard_capstone/`**: Aplikasi Streamlit untuk visualisasi analitik ulasan & perbandingan kompetitor.
- **`implementation-plan/`**: Dokumentasi arsitektur, skema Medallion (`07-medallion-schema.md`), kontrak API, dan checklist mingguan.

---

## 4. Cara Menjalankan Secara Lokal

### A. Backend Express (`port 5000`)
```bash
cd backend
cp .env.example .env   # isi kredensial DB, JWT secret, GEMINI_API_KEY, GOOGLE_PLACES_API_KEY, APIFY_API_TOKEN
npm install
npm run dev
```

### B. Frontend React (`port 5173`)
```bash
cd frontend
cp .env.example .env   # isi VITE_GOOGLE_MAPS_API_KEY & VITE_STREAMLIT_URL
npm install
npm run dev
```

### C. Dashboard Streamlit (`port 8501`)
```bash
cd streamlit-dashboard/dashboard_capstone
pip install -r requirements.txt
streamlit run app.py --server.port 8501
```

### D. AI / ML FastAPI Service (`port 8000`)
```bash
cd gen-ai
pip install -r requirements.txt
uvicorn api.main:app --host 0.0.0.0 --port 8000
```
