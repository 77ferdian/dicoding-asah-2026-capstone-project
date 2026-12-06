# API Contracts - Bakso Review Analysis API (v1.0.0)

## 🚀 Endpoint Summary

| Endpoint | Method | Description | Auth | Response Model |
| :--- | :--- | :--- | :--- | :--- |
| `/health` | `GET` | Cek status API dan model yang dimuat. | None | `HealthResponse` |
| `/predict-aspect` | `POST` | Analisis sentimen per aspek (`rasa`, `tempat`, `harga`, `pelayanan`) untuk 1 ulasan. | `X-API-Key` | `AspectResponse` |
| `/predict-sentiment` | `POST` | Analisis per aspek + label sentimen keseluruhan. | `X-API-Key` | `SentimentResponse` |
| `/summarize` | `POST` | Agregat statistik sentimen dari beberapa ulasan. | `X-API-Key` | `SummaryResponse` |

## 📝 Input & Output Schemas

### `ReviewIn` (Input `/predict-aspect` & `/predict-sentiment`)

| Field | Type | Description | Constraints |
| :--- | :--- | :--- | :--- |
| `text` | `string` | Ulasan pelanggan. | Min 3, Max 2000 karakter (setelah *strip*) |
| `min_confidence` | `float` (opsional) | Ambang batas skor untuk melabeli `uncertain`. | `0.0` - `1.0` |

### `BatchIn` (Input `/summarize`)

| Field | Type | Description | Constraints |
| :--- | :--- | :--- | :--- |
| `texts` | `List[string]` | Daftar ulasan pelanggan. | 1 - 500 item; tiap item 3 - 2000 karakter |
| `min_confidence` | `float` (opsional) | Ambang batas skor untuk melabeli `uncertain`. | `0.0` - `1.0` |

### `AspectResult` (Detail per Aspek)

| Field | Type | Description |
| :--- | :--- | :--- |
| `label` | `string` | Klasifikasi: `negative`, `not_mentioned`, `positive`, atau `uncertain` |
| `confidence` | `float` | Skor kepercayaan model untuk label tersebut. |
| `scores` | `Dict[string, float]` | Skor probabilitas per label. |

### `AspectResponse` (Output `/predict-aspect`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `text` | `string` | Teks asli yang diolah. |
| `clean_text` | `string` | Teks setelah *preprocessing* (stemming). |
| `aspects` | `Dict[string, AspectResult]` | Hasil klasifikasi untuk setiap aspek (`rasa`, `tempat`, `harga`, `pelayanan`). |

### `SentimentResponse` (Output `/predict-sentiment`)

Ekstensi dari `AspectResponse` dengan penambahan field berikut:

| Field | Type | Description |
| :--- | :--- | :--- |
| `overall` | `string` | Label sentimen menyeluruh: `positive`, `negative`, `mixed`, atau `neutral` |

### `AspectSummary` (Detail Agregat per Aspek)

| Field | Type | Description |
| :--- | :--- | :--- |
| `positive` | `int` | Jumlah ulasan positif untuk aspek ini. |
| `negative` | `int` | Jumlah ulasan negatif untuk aspek ini. |
| `not_mentioned` | `int` | Jumlah ulasan di mana aspek ini tidak disebutkan. |
| `uncertain` | `int` | Jumlah ulasan yang dilabeli `uncertain` untuk aspek ini. |
| `positive_share` | `Optional[float]` | Proporsi ulasan positif terhadap total `positive + negative` (bisa `null`). |

### `SummaryResponse` (Output `/summarize`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `total_reviews` | `int` | Jumlah total ulasan yang diproses dalam batch. |
| `aspects` | `Dict[string, AspectSummary]` | Statistik agregat untuk setiap aspek. |

### `HealthResponse` (Output `/health`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `status` | `string` | Status layanan (`ok` atau `degraded`). |
| `models_loaded` | `List[string]` | Daftar nama aspek model yang berhasil dimuat. |

## 🚨 Error Handling

Semua *error* dikembalikan dalam format seragam: `{"error": "http_CODE" | "validation_error" | "internal_error", "detail": "..."}`.

| Status Code | Error | Keterangan |
| :--- | :--- | :--- |
| `401` | `http_401` | API Key tidak valid atau tidak dikirim saat `API_KEY` aktif. |
| `422` | `validation_error` | Validasi *schema* gagal (input kosong, terlalu pendek/panjang, atau di luar batas). |
| `503` | `http_503` | Model belum siap dimuat. |
| `500` | `internal_error` | Kesalahan server tak terduga. |
