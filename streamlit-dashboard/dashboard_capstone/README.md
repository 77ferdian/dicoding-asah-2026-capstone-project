# Dashboard Kepuasan Pelanggan Bakso Lintang (A26-CS065)

Dashboard Streamlit untuk memahami ulasan Google Maps Bakso Lintang: ringkasan, analisis aspek
(rasa, harga, pelayanan, tempat), sentimen yang bisa ditelusuri bertingkat (tahun, bulan, hari),
perbandingan dengan lima bisnis lain, penelusuran ulasan, dan penjelasan metodologi.

## Struktur folder
```
dashboard_capstone/
  app.py                 aplikasi utama (semua halaman)
  lib/data.py            pemuatan & pengolahan data (pandas)
  lib/charts.py          pembuat grafik (Plotly)
  lib/ui.py              gaya tampilan & logika drill-down
  package/               paket data final (data, documentation, audit, manifest.json)
  .streamlit/config.toml tema tampilan
  requirements.txt
```

## Menjalankan (Windows PowerShell)
```powershell
cd "$HOME\Downloads\dashboard_capstone"
python -m venv .venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```
Dashboard terbuka di http://localhost:8501. Jalankan ulang hanya dua baris terakhir
(setelah aktivasi `.venv`) pada pemakaian berikutnya.

## Halaman
1. **Ringkasan** - angka utama, temuan otomatis, perkembangan ulasan, nada komentar per aspek.
2. **Ringkasan Aspek** - seberapa sering tiap aspek dibahas, nada komentar, contoh ulasan, kualitas klasifikasi.
3. **Sentimen menurut Waktu** - drill-down: klik tahun, bulan, lalu hari; di tingkat hari tampil ulasan aslinya.
4. **Perbandingan Bisnis** - enam bisnis secara deskriptif, termasuk drill-down jumlah ulasan per tahun/bulan/hari.
5. **Jelajah Ulasan** - saring dan unduh ulasan.
6. **Metodologi dan Kualitas Data** - definisi metrik, batasan, 19 pemeriksaan kualitas, kamus data.

## Memperbarui data
Ganti seluruh isi folder `package/` dengan paket data terbaru (struktur sama), lalu muat ulang dashboard.
Semua angka dibaca dari paket; tidak ada angka yang ditulis manual di kode.

## Deploy gratis (Streamlit Community Cloud)
1. Unggah folder ini ke repository GitHub.
2. Buka https://share.streamlit.io, pilih repository, file utama `app.py`.

## Catatan penting
- Analisis aspek hanya untuk Bakso Lintang; bisnis lain dibandingkan secara deskriptif.
- Sentimen berasal dari pseudo-label model, tanpa klaim akurasi terhadap penilaian manusia.
- Sentimen dihitung dari teks ulasan, bukan dari rating bintang.
