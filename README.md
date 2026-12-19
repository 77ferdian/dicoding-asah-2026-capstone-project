# Lintang Bakso Review Analytics — AI & Branch Expansion Platform

**Tim A26-CS065** | **Asah 2026 Capstone Project (Dicoding × GoTo)**  
**Mitra UMKM:** Lintang Bakso (Surabaya, Jawa Timur)

---

## 1. Deskripsi Singkat

Platform analitik berbasis web dan AI untuk membantu pemilik UMKM **Lintang Bakso** memetakan kepuasan pelanggan dari ulasan Google Maps, membandingkan performa dengan kompetitor selevel, mendapatkan ringkasan serta saran bisnis berbasis Generative AI, dan mengevaluasi kelayakan lokasi ekspansi cabang baru.

Seluruh fitur analitik dan AI dilayani melalui arsitektur terintegrasi:

```text
[ React SPA (Vite + Tailwind, :5173 dev / :80 Docker) ]
       ├── DashboardPage (embed Streamlit lewat proxy /dashboard/)
       ├── BenchmarkingPage
       └── ExpansionPage (Google Maps)
                 │ HTTP REST API (JSON + Bearer JWT)
                 ▼
[ Express.js Backend (:5000) ]
       ├── Auth & Users (JWT, Bcrypt, Joi)
       ├── Reviews & Competitors
       ├── Expansion (Google Places API New + Apify)
       └── AI Bridge ─────────────────────► [ FastAPI Gen AI & ML (:8000) ]
                 │                                 ├── ABSA 4 Aspek (LinearSVC)
                 ▼                                 ├── RAG (ChromaDB + Gemini Embedding)
[ PostgreSQL (Medallion: raw → staging → analytics) ] └── Chatbot & Insight (Gemini + Groq fallback)
```

- **Demo Aplikasi:** [https://34.128.106.48.sslip.io](https://34.128.106.48.sslip.io/)
- **Demo API:** [https://34.128.106.48.sslip.io/api/health](https://34.128.106.48.sslip.io/api/health)
- **Swagger / OpenAPI:** [https://34.128.106.48.sslip.io/docs](https://34.128.106.48.sslip.io/docs) (lokal: `http://localhost:8000/docs`)

> _Prototype untuk demonstrasi dan validasi capstone, belum ditujukan untuk operasional produksi penuh._

---

## 2. Permasalahan yang Diselesaikan

- **Pengguna sasaran:** Pemilik dan manajemen **Lintang Bakso**, Surabaya.
- **Masalah:** Sulit memahami sentimen pelanggan per aspek (rasa, harga, pelayanan, tempat) dari ribuan ulasan Google Maps, membandingkannya dengan kompetitor secara cepat, serta menilai lokasi kandidat cabang baru secara objektif.
- **Sebelum ada solusi:** Ulasan disortir manual per topik di Excel, lalu sesekali ditempel ke Gemini/ChatGPT secara terpisah. Proses ini memakan waktu, tidak terstruktur per aspek, dan belum terotomasi.

---

## 3. Sumber Data, Kompetitor, Library, dan API

### A. Dataset & Penambahan Variasi Data

Data utama berasal dari ulasan Google Maps **Bakso Lintang** sebanyak **1.800 ulasan** yang diambil melalui Apify (`1.293` ulasan bertulis dan `507` ulasan hanya rating/tanpa teks). Untuk memperkaya variasi bahasa, istilah kuliner Surabaya, serta memperbesar jumlah data pelatihan model ABSA, dataset dilengkapi dengan ulasan dari kompetitor bakso di Surabaya sehingga total data mentah pelatihan berjumlah **10.023 ulasan** dari **9 tempat** (rentang waktu 2016–2026).

### B. Daftar Bisnis Utama & Kompetitor

Berikut adalah profil bisnis utama dan 5 kompetitor utama yang dibandingkan di dashboard analitik (`perbandingan_bisnis.csv` & `backend/database/seeds/001_seed_businesses.sql`):

| Bisnis                                                | Peran        | Total Ulasan | Ulasan Bertulis | Rating Rata-rata | Alamat                                                                              | Google Maps                                                                                    |
| :---------------------------------------------------- | :----------- | :----------: | :-------------: | :--------------: | :---------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------- |
| **Bakso Lintang**                                     | Bisnis Utama |    1.800     | 1.293 (71,83%)  |      4,672       | Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya 60232                 | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.3175289,112.7222690) |
| **Bakso Mas Roy**                                     | Pesaing      |    3.594     | 1.670 (46,47%)  |      3,737       | Jl. Dr. Ir. H. Soekarno, Klampis Ngasem, Kec. Sukolilo, Surabaya 60117              | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.2922527,112.7810580) |
| **Bakso Omen Again**                                  | Pesaing      |    1.950     |  927 (47,54%)   |      4,561       | Jl. Raya Darmo Baru Barat No.19-I, Sonokwijenan, Kec. Sukomanunggal, Surabaya 60189 | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.2843461,112.7005948) |
| **Bakso Pratama**                                     | Pesaing      |    2.729     | 1.315 (48,19%)  |      4,561       | Jl. Raya Dukuh Kupang Barat No.111A, Dukuh Kupang, Kec. Dukuhpakis, Surabaya 60189  | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.2842517,112.7082558) |
| **Bakso So'un & Mie Ayam "Mojopahit"**                | Pesaing      |    1.950     | 1.009 (51,74%)  |      4,595       | Jl. Anjasmoro No.5b, Sawahan, Kec. Sawahan, Surabaya 60251                          | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.2592150,112.7316017) |
| **Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris** | Pesaing      |    1.950     |  913 (46,82%)   |      4,594       | Jl. Darmokali No.1E, Darmo, Kec. Wonokromo, Surabaya 60241                          | [Lihat di Google Maps](https://www.google.com/maps/search/?api=1&query=-7.2926469,112.7417471) |

_(Catatan: Untuk kebutuhan pelatihan model ML di `gen-ai/datasets/bakso_reviews_with_sentiment.csv`, turut ditambahkan ulasan dari 3 tempat bakso Surabaya lainnya: **Bakso Cak Pitung**, **Bakso Solo Pak Yahmin 1**, dan **Bakso Solo Pojok Kantor Pos**)._

### C. Ringkasan Library dan Dependensi

| Item                      | Jenis         | Sumber / Keterangan                                                                                                                                                                                                                                                   |
| :------------------------ | :------------ | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ulasan Google Maps        | Dataset       | Apify (`compass/google-maps-reviews-scraper`), 1.800 ulasan Bakso Lintang + ulasan kompetitor; PII dihapus & `reviewerId` di-hash SHA-256                                                                                                                             |
| Data berlabel ABSA        | Dataset       | `gen-ai/datasets/bakso_lintang_reviews_with_sentiment.csv` (1.069 baris) & `bakso_reviews_with_sentiment.csv` (8.954 baris)                                                                                                                                           |
| Kamus slang               | Kamus         | `gen-ai/resources/slang_dictionary.json` (disusun tim untuk normalisasi bahasa gaul/Jawa-Surabaya)                                                                                                                                                                    |
| Kamus stemming            | Kamus         | `gen-ai/resources/stemming_lemmatization_dictionary.json` (873 entri) + `Sastrawi==1.0.1`                                                                                                                                                                             |
| ML & NLP (`gen-ai/`)      | Library       | `scikit-learn==1.6.1`, `Sastrawi==1.0.1`, `numpy==2.2.1`, `joblib==1.4.2`, `fastapi==0.115.6`, `uvicorn==0.34.0`                                                                                                                                                      |
| RAG & LLM (`gen-ai/`)     | Library & API | `chromadb==0.6.3`, `google-genai==3.7.0` (embedding `gemini-embedding-001` 768-dim + LLM utama), `groq==1.7.0` (fallback LLM) — hanya untuk insight, ringkasan, dan chatbot. Tidak ada model embedding lokal (`sentence-transformers`/`torch` sengaja tidak dipasang) |
| Backend & DB (`backend/`) | Stack         | `express==4.18.3`, `pg==8.11.5` (PostgreSQL Medallion), `redis==6.4.0`, `jsonwebtoken`, `bcrypt`, `joi`, `apify-client`                                                                                                                                               |
| Frontend (`frontend/`)    | Stack         | `react==18.3.1`, `vite==5.4.11`, `tailwindcss==3.4.16`, `@tanstack/react-query`, `@react-google-maps/api`, `recharts`                                                                                                                                                 |

---

## 4. Preprocessing & Pipeline Data

### A. Pipeline Medallion (`pipeline/`)

Data diproses bertahap dari **Bronze** (`bronze.raw_apify_reviews`, anonimisasi PII) → **Silver** (`silver.businesses`, `silver.reviews_cleaned`) → **Gold** (`gold.review_aspect_sentiments`, materialized views `gold.mv_business_summary`, `gold.mv_daily_aggregation`, `gold.mv_daily_sentiment`).

### B. Preprocessing NLP (`gen-ai/notebooks/Sentiment_Analyisys_Bakso_lintang.ipynb` & `gen-ai/src/preprocess.py`)

1. **Deduplikasi & filter teks:** Dari **10.023** baris gabungan → hapus duplikat teks ulasan menjadi **9.948** baris → hapus baris kosong/terlalu pendek (< 2 token) menjadi **9.923** baris siap olah.
2. **Pembersihan teks:** Hapus pola rating aspek (mis. `rasa: 5/5`), hapus emoji, lowercase, hapus URL/mention/tanda baca/angka (`text_drop_special`).
3. **Normalisasi & Stemming:** Normalisasi slang (`slang_dictionary.json`), pertahankan kata negasi (`tidak`, `bukan`, `belum`, `kurang`, `jangan`, `tanpa` sebagai token gabungan seperti `tidak_enak`), lalu stemming dengan `stem_dict` + `Sastrawi` (dengan daftar `protected_words`). Konfigurasi disimpan ke `gen-ai/models/preprocess_config.json` agar inferensi API identik dengan training.
4. **Pelabelan ABSA:** Setiap ulasan diberi label independen untuk 4 aspek (`rasa`, `tempat`, `harga`, `pelayanan`) ke dalam 3 kelas: `positive`, `negative`, `not_mentioned`.
5. **Split data:** Stratified split **85% train / 15% test** (`test_size=0.15`, `random_state=42`, menghasilkan **1.445** baris data uji per aspek) dilakukan **sebelum** fitting `TfidfVectorizer` untuk mencegah _data leakage_, disertai 10-fold Cross-Validation pada tahap tuning.

### C. Penanganan Data & Resiliensi Model

- **Penanganan Ketidakseimbangan Kelas:** Menggunakan pembobotan `class_weight="balanced"` pada dataset penuh terbukti mengungguli teknik _undersampling_ di seluruh aspek (rata-rata Test Macro-F1 naik dari 0.7885 ke 0.8618).
- **Hyperparameter Tuning:** Penyetelan nilai `C` melalui 10-fold Cross-Validation meningkatkan Macro-F1 model LinearSVC dari 0.8618 ke 0.8670.
- **Isolasi Model Multi-Aspek:** 4 berkas model terpisah (`rasa.joblib`, `tempat.joblib`, `harga.joblib`, `pelayanan.joblib`) dilengkapi ambang skor minimum (`min_confidence`) untuk menandai klasifikasi meragukan sebagai `uncertain`.
- **Resiliensi Layanan Gen AI:** Diterapkan batas waktu komputasi (`LLM_TIMEOUT`), pengalihan otomatis Gemini ke Groq saat kuota habis, mekanisme jeda notifikasi kuota (`QuotaNotifier`), penyimpanan sementara hasil (`ResponseCache` TTL 1 jam berbasis hash SHA-256), serta pembatasan laju permintaan (`SlidingWindowRateLimiter`).

---

## 5. Model dan Perbandingan

Seluruh model klasifikasi dilatih sendiri dari awal menggunakan fitur `TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)`; tidak menggunakan AutoML ataupun API LLM untuk klasifikasi sentimen.

### Perbandingan Varian Data & Algoritma (`gen-ai/docs/tabel_perbandingan_model.md`)

| Varian Data                              | Model               | Mean Test Macro-F1 | Mean Accuracy | Status                           |
| :--------------------------------------- | :------------------ | :----------------: | :-----------: | :------------------------------- |
| `balanced` (undersampling)               | Logistic Regression |       0.7868       |    0.8676     | Tidak diekspor                   |
| `balanced` (undersampling)               | LinearSVC (SVM)     |       0.7885       |    0.8711     | Tidak diekspor                   |
| `unbalanced` (`class_weight="balanced"`) | Logistic Regression |       0.8469       |    0.9147     | Tidak diekspor                   |
| `unbalanced` (`class_weight="balanced"`) | LinearSVC (SVM)     |       0.8618       |    0.9282     | Tidak diekspor                   |
| `unbalanced_tuned` (10-fold CV)          | Logistic Regression |       0.8534       |    0.9225     | Tidak diekspor                   |
| `unbalanced_tuned` (10-fold CV)          | **LinearSVC (SVM)** |     **0.8670**     |  **0.9310**   | **Diekspor ke `gen-ai/models/`** |

### Perbandingan Detail per Aspek (Unbalanced Tuned: LR vs SVM)

| Aspek         | Best `C` (SVM) | LR CV Macro-F1 | SVM CV Macro-F1 | LR Test Macro-F1 | **SVM Test Macro-F1** | SVM Negative Precision |
| :------------ | :------------: | :------------: | :-------------: | :--------------: | :-------------------: | :--------------------: |
| `rasa`        |     `0.1`      |     0.7956     |   **0.8041**    |      0.7918      |      **0.8194**       |         0.7595         |
| `tempat`      |     `1.0`      |   **0.8755**   |     0.8752      |      0.8715      |      **0.8772**       |         0.8088         |
| `harga`       |     `1.0`      |     0.8919     |   **0.8965**    |      0.8868      |      **0.8991**       |         0.8816         |
| `pelayanan`   |     `1.0`      |     0.8688     |   **0.8718**    |      0.8634      |      **0.8722**       |         0.7778         |
| **Rata-rata** |       —        |     0.8580     |   **0.8619**    |      0.8534      |      **0.8670**       |           —            |

**Model terpilih:** `TF-IDF + LinearSVC (class_weight="balanced")`.  
**Alasan:** Unggul pada rata-rata 10-fold CV Macro-F1 (`0.8619` vs `0.8580`) maupun Test Macro-F1 (`0.8670` vs `0.8534`), menang di 3 dari 4 aspek, ukuran model ringan (`joblib`), dan inferensi sangat cepat untuk layanan REST API.

---

## 6. Fitur Aplikasi

### A. Antarmuka Web Utama (React SPA)

- **Autentikasi & Akun:** Login berbasis token JWT dan rute halaman terproteksi.
- **Dashboard Analisis Sentimen:** Menampilkan visualisasi analitik interaktif dari layanan Streamlit dengan penyesuaian tema otomatis.
- **Peta Daya Saing (Benchmarking):** Membandingkan rating rata-rata, volume ulasan, dan sebaran lokasi Lintang Bakso terhadap 5 kompetitor utama di Surabaya.
- **Evaluasi Ekspansi Cabang:**
  - Pencarian dan pemilihan kandidat lokasi ekspansi via Google Places API (New).
  - Penyesuaian radius pantau (500m – 3000m) untuk mendeteksi kompetitor di sekitar kandidat lokasi.
  - Pengaturan bobot kriteria kelayakan lokasi (_foot traffic_, kompetisi, sentimen kompetitor, aksesibilitas).
  - Kartu skor kelayakan lokasi, rincian per komponen, serta visualisasi celah aspek kompetitor (_Aspect Gap Chart_).
  - Tabel perbandingan komparatif antarkandidat lokasi dan rekomendasi strategis berbasis AI.
- **Asisten AI Interaktif (Chatbot Sidebar):** Konsultasi data ulasan dan strategi bisnes dengan dukungan tombol feedback pengguna (bermanfaat/tidak bermanfaat + alasan) yang disimpan tanpa data pribadi.
- **Preferensi Tampilan:** Mendukung tema antarmuka (gelap/terang) serta pemilihan bahasa (Indonesia dan Inggris).

### B. Dashboard Analitik (Streamlit)

Dashboard analitik dikembangkan menggunakan Streamlit untuk menyajikan hasil pengolahan dan analisis data ulasan pelanggan secara interaktif. Dashboard ini membantu pengguna memahami kondisi bisnis, memantau tren ulasan, mengevaluasi sentimen pelanggan, serta membandingkan performa bisnis bakso di Surabaya.
Fitur utama yang tersedia meliputi:
- **Ringkasan Bisnis:** Menampilkan indikator kinerja utama (*Key Performance Indicators/KPI*), ringkasan temuan penting, tren jumlah ulasan, serta riwayat rating pelanggan berdasarkan periode waktu tertentu.
- **Analisis Sentimen Berdasarkan Aspek:** Menyajikan distribusi sentimen positif, negatif, dan netral pada setiap aspek bisnis, dilengkapi tabel metrik terperinci serta contoh komentar pelanggan untuk memberikan gambaran mengenai pengalaman dan penilaian pelanggan.
- **Tren Sentimen Berdasarkan Waktu:** Menyediakan visualisasi perkembangan sentimen pelanggan secara berkala melalui fitur *drill-down* interaktif, mulai dari tingkat tahunan, bulanan, hingga tanggal tertentu, termasuk daftar ulasan pada periode yang dipilih.
- **Perbandingan Bisnis:** Menyajikan perbandingan metrik ulasan antarbisnis bakso di Surabaya melalui grafik dan visualisasi tren, sehingga pengguna dapat melihat perbedaan performa berdasarkan data ulasan pelanggan. Hasil perbandingan juga dapat diunduh dalam format CSV.
- **Eksplorasi Ulasan Pelanggan:** Memungkinkan pengguna menelusuri dan menyaring data ulasan berdasarkan bisnis, rentang tahun, rating, kata kunci, serta label aspek. Fitur ini dilengkapi dengan opsi ekspor data ke format CSV untuk mendukung analisis lebih lanjut.
- **Metodologi dan Kualitas Data:** Menyediakan dokumentasi mengenai alur pengolahan data, metodologi analisis, batasan penggunaan data, definisi metrik, hasil audit kualitas dataset, serta kamus data (*data dictionary*) sebagai bentuk transparansi proses analisis.

### C. Backend & Pengolahan Data (Express.js)

- Endpoint RESTful untuk autentikasi, profil bisnis, data kompetitor, dan agregasi ulasan.
- Layanan integrasi Google Places API dan Apify scraper untuk pengumpulan data kompetitor lokasi ekspansi.
- Lapisan _caching_ Redis untuk mempercepat respons kueri ulasan dan ekspansi.
- Jembatan komunikasi aman (_bridge_) antara antarmuka web dan layanan FastAPI Gen AI.

### D. Fitur Generatif & Chatbot (FastAPI + RAG)

- **Klasifikasi Permintaan (Intent Routing):** Menyaring pertanyaan pengguna ke dalam 4 kategori (sentimen, saran bisnis, kompetitor, luar konteks) serta memproses sapaan dan bantuan secara instan tanpa memanggil LLM.
- **Pencarian Kontekstual (RAG):** Mengambil bukti kutipan ulasan relevan menggunakan ChromaDB Vector Store dengan embedding Gemini `gemini-embedding-001` (768 dimensi, L2-normalized). Tidak ada model embedding lokal; jika embedding gagal (kuota/timeout/error), retrieval jatuh ke pencarian kata kunci (`keyword_fallback`).
- **Sintesis Jawaban:** Menyusun ringkasan objektif berbasis data riil menggunakan model Google Gemini sebagai penyedia utama dan Groq sebagai cadangan otomatis saat kuota habis.

---

## 7. REST API

### A. Modul Gen AI (`gen-ai/`, port `8000`)

| Endpoint             | Method | Fungsi                                                                                            |    Auth     |
| :------------------- | :----: | :------------------------------------------------------------------------------------------------ | :---------: |
| `/health`            | `GET`  | Cek status layanan dan daftar model aspek yang dimuat                                             |      —      |
| `/predict-aspect`    | `POST` | Analisis sentimen 4 aspek (`rasa`, `tempat`, `harga`, `pelayanan`) untuk 1 ulasan                 | `X-API-Key` |
| `/predict-sentiment` | `POST` | Sama seperti `/predict-aspect` ditambah label `overall` (`positive`/`negative`/`mixed`/`neutral`) | `X-API-Key` |
| `/summarize`         | `POST` | Agregasi statistik sentimen banyak ulasan (`1–500` teks) per aspek                                | `X-API-Key` |
| `/chat`              | `POST` | Chatbot analitik berbasis statistik + bukti ulasan (RAG + LLM)                                    | `X-API-Key` |
| `/chat/feedback`     | `POST` | Menyimpan feedback pengguna (`helpful`, `reason`) tanpa PII                                       | `X-API-Key` |
| `/metrics`           | `GET`  | Snapshot metrik in-memory (request, latensi, cache hit/miss, error)                               |      —      |

Contoh request `POST /predict-sentiment`:

```json
{ "text": "Bakso enak tapi tempat agak panas" }
```

Contoh response:

```json
{
  "text": "Bakso enak tapi tempat agak panas",
  "clean_text": "bakso enak tapi tempat agak panas",
  "aspects": {
    "rasa": {
      "label": "positive",
      "confidence": 0.89,
      "scores": { "negative": 0.04, "not_mentioned": 0.07, "positive": 0.89 }
    },
    "tempat": {
      "label": "negative",
      "confidence": 0.84,
      "scores": { "negative": 0.84, "not_mentioned": 0.11, "positive": 0.05 }
    },
    "harga": {
      "label": "not_mentioned",
      "confidence": 0.92,
      "scores": { "negative": 0.03, "not_mentioned": 0.92, "positive": 0.05 }
    },
    "pelayanan": {
      "label": "not_mentioned",
      "confidence": 0.91,
      "scores": { "negative": 0.04, "not_mentioned": 0.91, "positive": 0.05 }
    }
  },
  "overall": "mixed"
}
```

Kode error seragam (`{"error": "...", "detail": "..."}`): `401` API key tidak valid, `422` validasi input gagal, `429` rate limit terlampaui, `503` model belum siap atau kuota/layanan LLM tidak tersedia, `500` error internal server.

### B. Backend Express (`backend/`, port `5000`)

Menyediakan endpoint autentikasi JWT (`/api/auth/*`, `/api/users/*`), analitik ulasan & kompetitor (`/api/reviews/*`, `/api/competitors/*`), fitur ekspansi cabang via Google Places API (New) & Apify (`/api/expansion/*`), serta bridge ke layanan FastAPI (`/api/ai/*`).

---

## 8. Setup dan Cara Menjalankan

### Opsi 1: Docker Compose (Full Stack: ML + Backend + Frontend)

```bash
git clone https://github.com/77ferdian/dicoding-asah-2026-capstone-project.git
cd dicoding-asah-2026-capstone-project
cp .env.example .env      # satu .env di root dipakai Compose untuk semua service
                           # (isi kredensial DB, JWT, API key, Google Places, Apify)
docker compose up --build
```

### Opsi 2: Menjalankan Per Service Secara Lokal

#### 1. Modul Gen AI (`gen-ai/`, Python 3.11 / 3.12, port `8000`)

```bash
cd gen-ai
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # isi variabel sesuai kebutuhan
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

#### 2. Backend Express (`backend/`, Node.js, port `5000`)

```bash
cd backend
cp .env.example .env
npm install
npm run migrate
npm run seed:data
npm run dev
```

#### 3. Frontend React (`frontend/`, port `5173`)

```bash
cd frontend
cp .env.example .env   # isi VITE_API_URL, VITE_GOOGLE_MAPS_API_KEY, VITE_STREAMLIT_URL
npm install
npm run dev
```

#### 4. Dashboard Streamlit (`streamlit-dashboard/dashboard_capstone/`, port `8501`)

```bash
cd streamlit-dashboard/dashboard_capstone
pip install -r requirements.txt
streamlit run app.py --server.port 8501
```

#### Pengujian

```bash
# Unit & API tests Modul Gen AI
cd gen-ai
pip install -r requirements-dev.txt
pytest -v

# Unit tests Frontend
cd ../frontend
npm test
```

---

## 9. Link Model ML

Seluruh artefak model ML dan konfigurasi preprocessing tersimpan langsung di repository pada folder [`gen-ai/models/`](gen-ai/models/):

- [`rasa.joblib`](gen-ai/models/rasa.joblib)
- [`tempat.joblib`](gen-ai/models/tempat.joblib)
- [`harga.joblib`](gen-ai/models/harga.joblib)
- [`pelayanan.joblib`](gen-ai/models/pelayanan.joblib)
- [`model_meta.json`](gen-ai/models/model_meta.json)
- [`preprocess_config.json`](gen-ai/models/preprocess_config.json)

Contoh memuat dan menjalankan model dari Python (`gen-ai/src/predict.py`):

```python
from src.predict import ModelRegistry

registry = ModelRegistry(models_dir="models")
hasil = registry.analyze("Baksonya enak tapi tempatnya agak panas")
print(hasil["aspects"])
```

---

## 10. Batasan

- Akurasi pada slang baru, typo berat, atau bahasa daerah yang belum tercakup di `slang_dictionary.json` bisa kurang optimal.
- Data ulasan hanya merepresentasikan pelanggan yang menulis ulasan di Google Maps.
- Skor _confidence_ pada `LinearSVC` dihitung menggunakan _softmax_ atas `decision_function` (skor relatif, bukan probabilitas terkalibrasi).
- Fitur generatif dibatasi oleh kuota _free tier_ API LLM (Gemini / Groq).

---

## 11. Struktur Repository

```text
dicoding-asah-2026-capstone-project/
├── README.md
├── PROJECT_OVERVIEW.md
├── docker-compose.yml
├── perbandingan_bisnis.csv
├── backend/                        # REST API Express.js, migrasi PostgreSQL, & seeds
│   ├── database/
│   │   ├── migrations/             # 001_init_schema.sql, 002_medallion_schema.sql
│   │   ├── scripts/
│   │   └── seeds/                  # 001_seed_businesses.sql
│   └── src/
│       ├── middlewares/
│       ├── services/               # auth, users, reviews, competitors, expansion, ai, cache
│       └── utils/
├── frontend/                       # React SPA (Vite + Tailwind CSS)
│   └── src/
│       ├── components/
│       ├── contexts/
│       ├── features/expansion/     # Peta interaktif & evaluasi ekspansi cabang
│       ├── pages/                  # LoginPage, DashboardPage, BenchmarkingPage
│       └── utils/
├── gen-ai/                         # Layanan FastAPI ML (ABSA) & Generative AI (RAG + Chatbot)
│   ├── api/                        # main.py, schemas.py, rate_limit.py
│   ├── datasets/                   # Dataset berlabel ulasan Lintang Bakso & kompetitor
│   ├── docs/                       # api_contract.md, tabel_perbandingan_model.md
│   ├── generative/                 # router, prompts, llm, providers, vector_store, cache, quota
│   ├── models/                     # *.joblib, model_meta.json, preprocess_config.json
│   ├── notebooks/                  # Sentiment_Analyisys_Bakso_lintang.ipynb
│   ├── resources/                  # slang_dictionary.json, stemming_lemmatization_dictionary.json
│   ├── src/                        # preprocess.py, predict.py
│   ├── tests/                      # Pytest suite
│   ├── requirements.txt
│   └── Dockerfile
├── pipeline/                       # Pipeline ETL Medallion (bronze, silver, gold, refresh)
└── streamlit-dashboard/
    └── dashboard_capstone/         # Dashboard analitik Streamlit
```

---

## 12. Tim Pengembang (A26-CS065)

| ID             | Nama                 | Peran                   |
| :------------- | :------------------- | :---------------------- |
| `FS296B6Y0610` | Ferdian              | AI Full-Stack Developer |
| `FS296B6Y1417` | Panji Arya Maulana   | AI Full-Stack Developer |
| `FS296B6Y0093` | Ahmad Ghilman        | AI Full-Stack Developer |
| `DS284B6X0213` | Annisa Ramadhani     | Data Science Specialist |
| `DS284B6X1783` | Yanaka Sofia Pardede | Data Science Specialist |
| `AE013B6Y1611` | Sabilah Amiruddin    | Next-Gen AI Engineer    |
