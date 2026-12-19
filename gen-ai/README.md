# Bakso Review Analysis (Gen-AI / NLP)

Layanan API untuk analisis sentimen berbasis aspek (*Aspect-Based Sentiment Analysis* / ABSA) pada ulasan pelanggan UMKM bakso.

## 🔗 Sumber Daya
* [Google Drive - Gen AI](https://drive.google.com/drive/folders/1CIot9A-0KuKgrvfmQtMMYzYka6AgWzRh)

## 🎯 Aspek & Label
Model memprediksi 4 aspek secara independen:
* **Aspek:** `rasa`, `tempat`, `harga`, `pelayanan`
* **Label:** `positive`, `negative`, `not_mentioned` (atau `uncertain` jika `min_confidence` diisi dan skor di bawah ambang batas)

## 🧠 Model & Arsitektur
Semua model diekspor dari *notebook* training ke folder `models/` menggunakan `joblib`:
* **Algoritma:** `TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)` + `LinearSVC(class_weight="balanced")`
* **Seleksi Model:** Dipilih berdasarkan rata-rata 10-fold Cross-Validation *macro-F1* tertinggi (0.8619 vs 0.8579 untuk Logistic Regression) pada data `unbalanced_tuned` dengan varian teks `drop_special`.
* **Skor Confidence:** Karena `LinearSVC` tidak menyediakan `predict_proba`, skor dihitung menggunakan *softmax* atas `decision_function` (bersifat skor relatif, bukan probabilitas terkalibrasi).

### Performa Model (`models/model_meta.json`)
| Aspek | File Model | Best `C` | CV Macro-F1 | Test Macro-F1 | Negative Precision |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `rasa` | `rasa.joblib` | `0.1` | 0.8041 | 0.8194 | 0.7595 |
| `tempat` | `tempat.joblib` | `1.0` | 0.8752 | 0.8772 | 0.8088 |
| `harga` | `harga.joblib` | `1.0` | 0.8965 | 0.8991 | 0.8816 |
| `pelayanan` | `pelayanan.joblib` | `1.0` | 0.8718 | 0.8722 | 0.7778 |

### Perbandingan Model: SVM vs Logistic Regression (Unbalanced Tuned)
Dievaluasi pada data `unbalanced_tuned` (`class_weight="balanced"`, 10-fold `GridSearchCV` atas `C = [0.01, 0.1, 1.0, 10.0]`, varian teks `drop_special`).

| Aspek | LR CV Macro-F1 | SVM CV Macro-F1 | LR Test Macro-F1 | SVM Test Macro-F1 |
| :--- | :--- | :--- | :--- | :--- |
| `rasa` | 0.7956 | **0.8041** | 0.7918 | **0.8194** |
| `tempat` | **0.8755** | 0.8752 | 0.8715 | **0.8772** |
| `harga` | 0.8919 | **0.8965** | 0.8868 | **0.8991** |
| `pelayanan` | 0.8688 | **0.8718** | 0.8634 | **0.8722** |
| **Rata-rata** | 0.8580 | **0.8619** | 0.8534 | **0.8670** |

LinearSVC dipilih sebagai model *default* karena rata-rata 10-fold CV macro-F1 lebih tinggi (0.8619 vs 0.8580) dan unggul di 3 dari 4 aspek (`rasa`, `harga`, `pelayanan`). Di aspek `tempat`, Logistic Regression hanya unggul 0.0003 pada CV dan kalah pada *test set*.

### Perbandingan Data: Balanced vs Unbalanced
Di notebook, seluruh aspek dievaluasi pada *test set* yang sama (1.445 baris per aspek). Varian `balanced` melakukan *undersampling* data latih ke jumlah kelas minoritas tanpa `class_weight`, sedangkan `unbalanced` memakai seluruh data latih dengan `class_weight="balanced"`.

| Varian Data | Model | Mean Test Macro-F1 | Mean Accuracy | Status |
| :--- | :--- | :--- | :--- | :--- |
| `balanced` | Logistic Regression | 0.7868 | 0.8676 | Tidak diekspor |
| `balanced` | LinearSVC (SVM) | 0.7885 | 0.8711 | Tidak diekspor |
| `unbalanced` | Logistic Regression | 0.8469 | 0.9147 | Tidak diekspor |
| `unbalanced` | LinearSVC (SVM) | 0.8618 | 0.9282 | Tidak diekspor |
| `unbalanced_tuned` | Logistic Regression | 0.8534 | 0.9225 | Tidak diekspor |
| `unbalanced_tuned` | **LinearSVC (SVM)** | **0.8670** | **0.9310** | **Diekspor ke `models/`** |

Detail Test Macro-F1 per aspek untuk `balanced` vs `unbalanced` (sebelum tuning):

| Aspek | Balanced (LR) | Balanced (SVM) | Unbalanced (LR) | Unbalanced (SVM) |
| :--- | :--- | :--- | :--- | :--- |
| `rasa` | 0.7420 | 0.7322 | 0.7862 | **0.7985** |
| `tempat` | 0.8463 | 0.8436 | 0.8637 | **0.8772** |
| `harga` | 0.8092 | 0.8134 | 0.8760 | **0.8991** |
| `pelayanan` | 0.7497 | 0.7648 | 0.8616 | **0.8722** |

Menggunakan data penuh dengan `class_weight="balanced"` mengungguli *undersampling* di semua aspek karena data latih jauh lebih besar (8.182–8.186 baris vs 1.578–3.213 baris setelah *undersampling*).

## 📓 Notebook & Preprocessing
* **Notebook:** `notebooks/Sentiment_Analyisys_Bakso_lintang.ipynb`
  * Eksplorasi data ulasan (`datasets/bakso_reviews_with_sentiment.csv`, `datasets/bakso_lintang_reviews_with_sentiment.csv`).
  * Pembersihan teks (`clean_text`) dan *stemming* (`stem_text`) menghasilkan kolom `text_drop_special`.
  * Pelatihan dan *hyperparameter tuning* (10-fold CV) untuk Logistic Regression & LinearSVC.
  * Ekspor model SVM terbaik ke `models/*.joblib`, metadata ke `models/model_meta.json`, dan konfigurasi kamus ke `models/preprocess_config.json`.
* **Konsistensi Preprocessing:** `src/preprocess.py` (`TextPreprocessor`) membaca `models/preprocess_config.json` (berisi `slang_dict`, `stem_dict`, `stopwords`, `negation_words`, `protected_words`, `valid_aspects`, serta Sastrawi stemmer) sehingga preprocessing di API identik dengan saat training.

## 🔎 RAG Vector Store (Task 6)

`generative/vector_store.py` menyediakan **ChromaDB persistent** untuk dua koleksi:

- `reviews_gemini001_768`: dokumen `clean_text`/ulasan bersih, metadata `business_id`, `business_name`, `is_main`, `stars`, `review_date`, `aspek_sentimen`, `external_review_id`, serta `place_id`/`address`.
- `business_profiles_gemini001_768`: profil bisnis + kompetitor + ringkasan (`pros`, `cons`, `dominant_keywords`, `summary_text`, `summary`), metadata `business_id`, `name`, `is_main`, `place_id`, `address`, `rating`.

Embedding model (produksi, satu-satunya):

```text
gemini-embedding-001 (768 dimensi, L2-normalized, via GEMINI_API_KEY)
```

Tidak ada model embedding lokal: `sentence-transformers` dan `torch` sengaja tidak dipasang (lihat `requirements.txt`). Dokumen di-embed dengan task type `RETRIEVAL_DOCUMENT` dan query dengan `RETRIEVAL_QUERY` (`generative/embeddings.py`). Jika embedding gagal (kuota/timeout/error), retrieval jatuh ke pencarian kata kunci (`keyword_fallback`).

Konfigurasi:

```bash
CHROMA_PATH=./chroma_db
```

Ingest awal (fallback CSV `datasets/`; bentuk input kompatibel Medallion `staging.reviews_cleaned`, `staging.businesses`, `analytics.competitor_ai_summaries`):

```bash
python - <<'PY'
from generative.vector_store import ingest_reviews, ingest_business_profiles

ingest_reviews(limit=None)
ingest_business_profiles()
PY
```

Contoh pencarian terisolasi per bisnis:

```python
from generative.vector_store import search_reviews, search_business_profiles

search_reviews(
    query="Bagaimana sentimen rasa?",
    k=4,
    filter_usaha="Bakso Lintang",  # juga cocok alias Lintang Bakso
)

search_reviews(
    query="Apa kelebihan Bakso Pak Djo?",
    k=3,
    filter_usaha="Bakso Pak Djo",  # hanya ulasan Pak Djo
)

search_business_profiles(query="kelebihan kompetitor", k=3, filter_usaha="Mas Roy")
```

Catatan skema DB final adalah `backend/database/MEDALLION_SCHEMA.md`; tabel relevan: `staging.reviews_cleaned`, `staging.businesses`, `analytics.review_aspect_sentiments`, `analytics.competitor_ai_summaries`. Sinkronisasi incremental masuk Task 7.

## 🚀 Cara Menjalankan API

1. **Siapkan environment & install dependensi** (disarankan Python 3.12):
   ```bash
   cd gen-ai
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Konfigurasi `.env`** (opsional):
   ```bash
   cp .env.example .env
   # Isi API_KEY jika ingin mengaktifkan autentikasi X-API-Key
   ```
3. **Jalankan server:**
   ```bash
   uvicorn api.main:app --host 0.0.0.0 --port 8000
   ```
   Dokumentasi interaktif Swagger tersedia di `http://localhost:8000/docs`.

## 🧪 Menjalankan Pengujian
```bash
pip install -r requirements-dev.txt
pytest -v
```
