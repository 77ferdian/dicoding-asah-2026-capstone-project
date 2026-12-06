# Tabel Perbandingan Model (SVM vs LR)
(Dibuat dari README.md, mencakup CV dan Test Macro-F1)

| Aspek | LR CV Macro-F1 | SVM CV Macro-F1 | LR Test Macro-F1 | SVM Test Macro-F1 |
| :--- | :--- | :--- | :--- | :--- |
| `rasa` | 0.7956 | **0.8041** | 0.7918 | **0.8194** |
| `tempat` | **0.8755** | 0.8752 | 0.8715 | **0.8772** |
| `harga` | 0.8919 | **0.8965** | 0.8868 | **0.8991** |
| `pelayanan` | 0.8688 | **0.8718** | 0.8634 | **0.8722** |
| **Rata-rata** | 0.8580 | **0.8619** | 0.8534 | **0.8670** |

# Tabel Perbandingan Data (Balanced vs Unbalanced)
(Dievaluasi pada *test set* yang sama)

| Varian Data | Model | Mean Test Macro-F1 | Mean Accuracy | Status |
| :--- | :--- | :--- | :--- | :--- |
| `balanced` | LR | 0.7868 | 0.8676 | Tidak diekspor |
| `balanced` | SVM | 0.7885 | 0.8711 | Tidak diekspor |
| `unbalanced` | LR | 0.8469 | 0.9147 | Tidak diekspor |
| `unbalanced` | SVM | 0.8618 | 0.9282 | Tidak diekspor |
| `unbalanced_tuned` | LR | 0.8534 | 0.9225 | Tidak diekspor |
| `unbalanced_tuned` | **SVM** | **0.8670** | **0.9310** | **Diekspor ke `models/`** |

Detail Test Macro-F1 per aspek untuk `balanced` vs `unbalanced` (sebelum tuning):

| Aspek | Balanced (LR) | Balanced (SVM) | Unbalanced (LR) | Unbalanced (SVM) |
| :--- | :--- | :--- | :--- | :--- |
| `rasa` | 0.7420 | 0.7322 | 0.7862 | **0.7985** |
| `tempat` | 0.8463 | 0.8436 | 0.8637 | **0.8772** |
| `harga` | 0.8092 | 0.8134 | 0.8760 | **0.8991** |
| `pelayanan` | 0.7497 | 0.7648 | 0.8616 | **0.8722** |

**Kesimpulan:** Menggunakan data penuh dengan `class_weight="balanced"` mengungguli *undersampling* di semua aspek karena data latih jauh lebih besar (8.182–8.186 baris vs 1.578–3.213 baris setelah *undersampling*).