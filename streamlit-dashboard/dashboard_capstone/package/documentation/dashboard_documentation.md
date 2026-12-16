# Dashboard Data Documentation

## Project Identity

| Item | Description |
|---|---|
| Project ID | A26-CS065 |
| Project | Pemetaan Kepuasan Pelanggan dan Daya Saing Bisnis Bakso Lintang Berdasarkan Ulasan Digital |
| Main Business | Bakso Lintang |
| Location | Surabaya, Indonesia |
| Dashboard Framework | Streamlit |
| Data Package | dashboard_final_package |

## 1. Documentation Overview

Dokumentasi ini menjelaskan struktur dataset, definisi kolom, dan definisi metrik
yang digunakan dalam dashboard analisis ulasan pelanggan dan perbandingan bisnis.

| Documentation Item | Count |
|---|---:|
| Dataset documented | 11 |
| Unique datasets in data dictionary | 11 |
| Columns documented | 104 |
| Metric definitions | 10 |
| Columns requiring review | 0 |

## 2. Dataset Inventory

| dataset                   | description                                                                                   |   rows |   columns |
|:--------------------------|:----------------------------------------------------------------------------------------------|-------:|----------:|
| historical_reviews.csv    | Data historis ulasan enam bisnis, termasuk atribut ulasan dan hasil ABSA Bakso Lintang.       |  13973 |        30 |
| business_summary.csv      | Ringkasan jumlah ulasan dan karakteristik data untuk setiap bisnis.                           |      6 |         8 |
| yearly_aggregation.csv    | Agregasi jumlah ulasan dan karakteristik ulasan berdasarkan bisnis dan tahun.                 |     44 |         7 |
| monthly_aggregation.csv   | Agregasi jumlah ulasan dan karakteristik ulasan berdasarkan bisnis dan bulan.                 |    490 |         9 |
| daily_aggregation.csv     | Agregasi jumlah ulasan dan karakteristik ulasan berdasarkan bisnis dan tanggal.               |   7034 |        11 |
| aspect_summary.csv        | Ringkasan hasil ABSA untuk aspek Rasa, Harga, Pelayanan, dan Tempat pada Bakso Lintang.       |      4 |         8 |
| yearly_sentiment.csv      | Agregasi hasil sentimen ABSA berdasarkan aspek dan tahun.                                     |     35 |         6 |
| monthly_sentiment.csv     | Agregasi hasil sentimen ABSA berdasarkan aspek dan bulan.                                     |    266 |         6 |
| classification_status.csv | Distribusi status klasifikasi pseudo-label pada hasil ABSA.                                   |     20 |         3 |
| business_comparison.csv   | Perbandingan deskriptif enam bisnis berdasarkan jumlah ulasan, rating, dan ketersediaan teks. |      6 |        10 |
| yearly_comparison.csv     | Perbandingan deskriptif jumlah ulasan dan rating bisnis berdasarkan tahun.                    |     44 |         6 |

## 3. Data Dictionary

File `data_dictionary.csv` merupakan referensi utama definisi setiap kolom.

Kolom dokumentasi meliputi:
- `dataset`: nama file dataset.
- `column_name`: nama kolom.
- `data_type`: tipe data.
- `non_null_count`: jumlah nilai yang tersedia.
- `null_count`: jumlah nilai kosong.
- `description`: definisi dan makna kolom.
- `definition_status`: status peninjauan definisi.

Status definisi saat dokumentasi ini dibangun:

{
  "DEFINED": 75,
  "SEMANTICALLY_REVIEWED": 29
}

## 4. Dashboard Metric Definitions

| metric                  | definition                                                                      | formula                                               | denominator                                                    | interpretation                                                         |
|:------------------------|:--------------------------------------------------------------------------------|:------------------------------------------------------|:---------------------------------------------------------------|:-----------------------------------------------------------------------|
| Total Reviews           | Jumlah seluruh ulasan pada filter atau kelompok yang dipilih.                   | COUNT(reviewId)                                       | Tidak berlaku                                                  | Menggambarkan volume ulasan yang tersedia dalam dataset.               |
| Reviews With Text       | Jumlah ulasan yang memiliki teks.                                               | COUNT(has_text = True)                                | Total reviews                                                  | Menunjukkan jumlah ulasan yang dapat menyediakan informasi tekstual.   |
| Text Coverage           | Persentase ulasan yang memiliki teks.                                           | (Reviews With Text / Total Reviews) * 100             | Total reviews pada bisnis dan filter yang dipilih              | Menunjukkan ketersediaan teks, bukan kualitas atau kepuasan pelanggan. |
| Average Stars           | Rata-rata rating bintang pada kelompok ulasan.                                  | MEAN(stars)                                           | Ulasan dengan nilai stars valid                                | Statistik rating deskriptif. Tidak digunakan sebagai label sentimen.   |
| ABSA Reviews            | Jumlah review Bakso Lintang yang masuk ke dataset analisis ABSA.                | COUNT(has_absa = True)                                | Total reviews Bakso Lintang                                    | Hanya review yang dianalisis ABSA yang masuk ke perhitungan ini.       |
| Aspect Mention Rate     | Persentase hasil ABSA yang menyatakan aspek disebutkan.                         | (Mentioned / (Mentioned + Not Mentioned)) * 100       | Hasil ABSA dengan status mention yang valid pada aspek terkait | Mengukur frekuensi pembahasan aspek, bukan tingkat kepuasan.           |
| Positive Sentiment Rate | Persentase sentimen positif dari hasil sentimen yang berhasil diklasifikasikan. | (Positive / (Positive + Negative)) * 100              | Hasil pseudo-label positif dan negatif pada aspek terkait      | Tidak memasukkan hasil neutral, mixed, atau low confidence.            |
| Negative Sentiment Rate | Persentase sentimen negatif dari hasil sentimen yang berhasil diklasifikasikan. | (Negative / (Positive + Negative)) * 100              | Hasil pseudo-label positif dan negatif pada aspek terkait      | Tidak memasukkan hasil neutral, mixed, atau low confidence.            |
| Unclassified Results    | Jumlah hasil ABSA yang tidak memperoleh label positif atau negatif.             | COUNT(sentiment IS NULL) pada hasil ABSA yang relevan | Hasil ABSA pada aspek terkait                                  | Jangan dipaksakan menjadi positif atau negatif.                        |
| Active Review Years     | Jumlah tahun kalender yang memiliki ulasan tercatat.                            | COUNT(DISTINCT review_year)                           | Tidak berlaku                                                  | Bukan ukuran usia bisnis atau tahun operasional.                       |

## 5. Important Data Interpretation Notes

### 5.1 Review Text Availability

`text_status` membedakan review yang memiliki teks (`HAS_TEXT`) dan review
tanpa teks (`NO_TEXT`). Rating bintang tidak digunakan sebagai pengganti
sentimen teks.

### 5.2 ABSA Coverage

Analisis Aspect-Based Sentiment Analysis (ABSA) pada paket ini hanya diterapkan
pada Bakso Lintang.

Jumlah seluruh review Bakso Lintang adalah 1.800, sedangkan review yang memiliki
hasil ABSA adalah 1.289. Kedua angka tersebut memiliki cakupan yang berbeda.

### 5.3 ABSA Null Values

Nilai null pada kolom ABSA tidak otomatis berarti aspek tidak disebut.

- `True`: aspek disebut dalam review yang dianalisis.
- `False`: aspek tidak disebut dalam review yang dianalisis.
- `NOT_MENTIONED`: status bahwa aspek tidak dibahas.
- `null`: hasil ABSA tidak tersedia pada baris tersebut.

### 5.4 Sentiment Classification

Sentimen aspek yang berhasil ditetapkan menggunakan label `POSITIVE` dan
`NEGATIVE`.

Hasil netral, mixed, atau hasil yang tidak memenuhi kondisi klasifikasi
dipertahankan sebagai status tidak terklasifikasi dan tidak dipaksakan menjadi
sentimen positif atau negatif.

Sentimen berasal dari analisis teks ulasan, bukan dari rating bintang.

### 5.5 Teacher Model Confidence

Kolom `absa_teacher_confidence_*` berisi skor confidence teacher model jika
tersedia. Skor tersebut menunjukkan tingkat keyakinan model, bukan akurasi
terhadap ground-truth atau label manusia.

Proyek ini tidak menggunakan analytics-standard human labels untuk mengklaim
akurasi klasifikasi berdasarkan penilaian manusia.

### 5.6 Competitor Comparison

Analisis kompetitor bersifat deskriptif berdasarkan data review yang tersedia.
ABSA tidak diterapkan pada bisnis kompetitor.

Perbedaan jumlah review, periode pengamatan, dan ketersediaan teks perlu
dipertimbangkan saat membaca perbandingan. Volume review dan rating tidak
secara otomatis membuktikan tingkat kepuasan atau keunggulan bisnis.

### 5.7 Temporal Data

- `review_date`: waktu review sebagaimana tersedia pada data historis.
- `scrapedAt`: waktu pengambilan data melalui scraping.
- `year_month`: kunci periode bulanan dalam format YYYY-MM.
- `review_date_key`: kunci tanggal dalam format YYYY-MM-DD.

Waktu review dan waktu scraping merupakan dua informasi yang berbeda.

## 6. Source of Truth and Usage

Paket ini merupakan paket data dan dokumentasi untuk persiapan dashboard serta
handoff integrasi.

Paket ini tidak dengan sendirinya membuktikan bahwa data telah diimpor ke
PostgreSQL atau bahwa integrasi backend/frontend telah selesai.

PostgreSQL tetap menjadi target single source of truth untuk integrasi aplikasi
sesuai kesepakatan implementasi tim.

## 7. Documentation Validation

Dokumentasi ini dibangun berdasarkan artifact yang tersedia pada
`dashboard_final_package`.

Waktu pembaruan: 2026-12-06T22:28:01.593007+00:00
