# Rencana Implementasi dan Panduan Integrasi Redis pada Platform Lintang Bakso

Dokumen ini disusun sebagai panduan teknis dan rencana implementasi (*implementation plan*) untuk mengintegrasikan **Redis** (*Remote Dictionary Server*) sebagai lapisan *server-side caching* pada backend Express.js proyek **Lintang Bakso** (Tim Capstone A26-CS065, Program Asah 2026). Seluruh rancangan teknis di dalamnya memadukan cetak biru arsitektur dari dokumentasi proyek *Lintang Bakso*—yang idealnya ditempatkan di dalam direktori `implementation-plan/` sejajar dengan `07-medallion-schema.md` serta kontrak API tim—dengan pola implementasi *in-memory caching* dan *deployment* Amazon ElastiCache dari materi *Belajar Fundamental Back-End dengan JavaScript*.

---

## 1. Mengapa Arsitektur Lintang Bakso Membutuhkan Lapisan Cache Redis

Pada arsitektur sistem saat ini, backend Express.js yang berjalan di port `5000` berperan sebagai pusat orkestrasi data antara antarmuka React SPA (port `5173`), database relasional PostgreSQL berbasis arsitektur Medallion (`bronze → silver → gold`), layanan analitik ML/GenAI berbasis FastAPI (port `8000`), serta integrasi API pihak ketiga seperti Google Places API (New), Apify, dan Gemini API. Tanpa lapisan penyangga di sisi server, setiap permintaan pembacaan data (*read request*) dari klien harus melewati proses *query* ke disk PostgreSQL atau memicu pemanggilan ke layanan eksternal yang berlatensi tinggi.

Penerapan **server-side caching** dengan menyisipkan Redis di antara server aplikasi Express.js dan sumber data asli bertujuan meminimalkan interaksi berulang ke database maupun layanan eksternal. Berdasarkan materi *Caching Menggunakan Amazon ElastiCache*, Redis menyimpan data dalam format *key-value* langsung di memori utama (RAM), sehingga operasi baca dan tulis berlangsung dalam hitungan sub-milidetik—jauh lebih cepat dibandingkan pembacaan dari *hard disk* pada database relasional. Selain mempercepat waktu respons API, mekanisme ini juga menjaga stabilitas server PostgreSQL agar tidak kewalahan saat terjadi lonjakan permintaan.

| Dimensi Perbandingan | PostgreSQL (Penyimpanan Persisten) | Redis (Server-Side In-Memory Cache) |
| :--- | :--- | :--- |
| **Lokasi Penyimpanan** | *Hard disk* / SSD (persisten) | Memori utama / RAM (*in-memory*) |
| **Peran dalam Arsitektur** | Sumber kebenaran utama (*bronze → silver → gold*) | Penyimpanan sementara untuk *subset* data berulang |
| **Karakteristik Latensi** | Relatif lebih lambat karena I/O disk dan *query* kompleks | Sub-milidetik untuk operasi baca/tulis *key-value* |
| **Ketahanan Data** | Data tetap aman meski server *restart* atau *crash* | Bersifat sementara; data hilang jika server Redis mati |
| **Fungsi Utama** | Menyimpan data terstruktur, relasi, dan histori analitik | Mempercepat respons baca dan menekan beban database/API |

Meskipun sangat cepat, Redis dirancang sebagai pelengkap dan bukan pengganti PostgreSQL karena sifat penyimpanannya yang sementara di memori. Oleh karena itu, seluruh data inti analitik pada lapisan `bronze`, `silver`, dan `gold` tetap harus tersimpan secara persisten di PostgreSQL, sementara Redis hanya menampung salinan hasil bacaan yang memenuhi kriteria *caching*.

---

## 2. Pemetaan Kandidat Data dan Strategi Kunci pada Layanan Backend

Mengacu pada materi *Pengertian Cache*, tidak semua jenis data cocok disimpan di dalam Redis. Data yang menjadi kandidat ideal adalah data yang membutuhkan *query* kompleks dan waktu proses lama, data yang relatif statis serta sering diakses, atau informasi yang tetap valid dalam jangka waktu relatif panjang. Selain itu, Redis juga umum dimanfaatkan untuk manajemen sesi dan *token caching* guna mempercepat validasi pengguna.

Jika prinsip tersebut dipetakan ke struktur direktori `backend/src/services/` milik *Lintang Bakso*, terdapat beberapa titik beban kerja yang sangat diuntungkan oleh kehadiran Redis. Penentuan batas waktu kedaluwarsa (*Time-To-Live* / TTL) pada setiap kunci menjadi krusial agar data analitik tidak kedaluwarsa saat ada pembaruan ulasan atau parameter kompetitor.

| Layanan pada `backend/src/services/` | Karakteristik Beban Kerja Saat Ini | Kesesuaian dengan Kriteria Cache | Strategi Penerapan & Penanganan Konsistensi |
| :--- | :--- | :--- | :--- |
| **`reviews/`** | Mengelola ringkasan sentimen ulasan Google Maps pada 4 aspek (Rasa, Harga, Pelayanan, Tempat) dari lapisan Medallion PostgreSQL. | Sangat sesuai: melibatkan agregasi/komputasi *query* dan sering diakses untuk tampilan dasbor. | Simpan hasil ringkasan sentimen per filter/cabang dengan TTL standar (misalnya 3600 detik), lalu hapus kunci saat proses pembaruan ulasan selesai. |
| **`competitors/`** | Mengolah perbandingan Lintang Bakso dengan 3–5 kompetitor selevel (jumlah ulasan, distribusi rating, kata kunci dominan). | Sangat sesuai: data perbandingan relatif stabil dalam rentang waktu tertentu dan melibatkan *query* komparasi berat. | Cache hasil *benchmarking* per grup kompetitor; lakukan *cache invalidation* jika daftar kompetitor atau data ulasan diperbarui. |
| **`expansion/`** | Menilai kelayakan lokasi kandidat cabang baru secara *ad-hoc* via Google Places API (New) dan *scraping* Apify. | Sangat sesuai untuk parameter lokasi yang berulang: panggilan API eksternal dan *scraping* memakan waktu dan kuota. | Cache respons pencarian lokasi atau hasil *scoring* berbasis koordinat/ID tempat dengan TTL terukur agar kuota API eksternal lebih hemat. |
| **`ai/`** | Menjembatani Gemini API (`ai_cache`) serta bertindak sebagai *proxy* ke layanan FastAPI (`gen-ai/`) untuk inferensi ABSA dan GenAI. | Sangat sesuai: inferensi model ML dan *generative AI* memiliki waktu proses tinggi dan biaya API. | Gunakan Redis untuk melengkapi atau menstandarkan mekanisme `ai_cache` yang sudah ada di memori server sebelum meneruskan permintaan ke `gen-ai/` atau Gemini API. |
| **`authentications/` & `users/`** | Menangani registrasi, login, *refresh token*, dan *logout* menggunakan JWT, `bcrypt`, serta validasi `Joi`. | Opsional untuk *token caching* / *session store*, meski JWT pada dasarnya sudah bersifat *stateless*. | Tetap pertahankan alur JWT yang ada; Redis dapat ditambahkan di tahap lanjutan bila diperlukan daftar blokir token (*revocation*). |

Pembagian strategi di atas memastikan tim pengembang tidak membuang kapasitas RAM untuk data yang jarang diakses atau berubah setiap detik. Pada tahap awal implementasi, tim disarankan memprioritaskan integrasi Redis pada layanan **`reviews/`** dan **`competitors/`** karena keduanya melayani pembacaan data teragregasi dari PostgreSQL, baru kemudian memperluasnya ke **`expansion/`** dan **`ai/`**.

---

## 3. Fase 1: Instalasi dan Verifikasi Redis di Lingkungan Lokal

Sebelum menulis kode integrasi di `backend/`, setiap anggota tim pengembang harus menyiapkan server Redis yang berjalan secara lokal di perangkat masing-masing. Berdasarkan panduan pada materi *Memasang Redis secara Lokal*, langkah instalasi menyesuaikan sistem operasi yang digunakan, dengan **Memurai** sebagai solusi resmi bagi pengguna Windows karena Redis tidak lagi mendukung Windows secara langsung.

Untuk memastikan lingkungan lokal berjalan seragam di port bawaan Redis (`6379`), ikuti tahapan instalasi dan verifikasi berikut secara berurutan:

1. **Instalasi Server Redis Lokal**: Bagi pengembang pengguna **Windows**, unduh dan pasang **Memurai** versi gratis melalui situs resminya dengan menyetujui opsi bawaan—pastikan opsi penambahan ke *PATH* tetap tercentang dan layanan dijalankan sebagai *Windows Service* di port `6379`. Bagi pengembang pengguna **macOS**, **Ubuntu**, atau **Docker**, gunakan metode instalasi standar masing-masing platform agar server Redis aktif di port `6379`.
2. **Verifikasi Koneksi melalui CLI**: Buka terminal (PowerShell atau Command Prompt di Windows), lalu jalankan klien baris perintah Memurai untuk memastikan layanan merespons dengan benar.

```bash
memurai-cli
ping
```

3. **Pemeriksaan Respons Server**: Terminal harus mengembalikan balasan `PONG` sebagai tanda bahwa layanan Redis lokal sudah aktif dan siap menerima koneksi dari aplikasi Express.js.
4. **Pengenalan Operasi Dasar Key-Value**: Sebelum beralih ke kode Node.js, pahami empat perintah dasar CLI Redis yang menjadi fondasi seluruh mekanisme *caching* di backend, yakni menyimpan data tanpa batas waktu, menyimpan data dengan TTL (dalam detik), membaca data, dan menghapus data.

```bash
SET <key> <value>
SET <key> <value> EX <detik>
GET <key>
DEL <key>
```

Pengujian perintah dasar melalui CLI ini penting untuk membiasakan tim dalam memeriksa isi *cache* secara langsung saat melakukan *debugging* selama proses pengembangan fitur di `backend/`.

---

## 4. Fase 2: Pembangunan Layanan Cache pada Backend Express.js

Setelah server Redis lokal dipastikan aktif, langkah berikutnya adalah memasang pustaka klien resmi pada direktori `backend/` dan membangun modul pembungkus (*wrapper*) `CacheService` yang terisolasi. Pemisahan modul ini mengikuti praktik arsitektur *clean separation of concerns* sebagaimana diterapkan pada proyek *Notes API* di kelas *Belajar Fundamental Back-End dengan JavaScript*, sehingga logika koneksi Redis tidak bercampur dengan logika bisnis di dalam *repository* maupun *controller*.

Proses penyiapan kode dasar di dalam direktori `backend/` dilakukan melalui tiga tahap terstruktur:

1. **Instalasi Paket `redis`**: Masuk ke direktori `backend/` sesuai petunjuk pada `PROJECT_OVERVIEW.md`, lalu pasang paket klien resmi Node.js dengan nama paket huruf kecil semua (*case-sensitive*).

```bash
cd backend
npm install redis
```

2. **Konfigurasi Variabel Lingkungan (`.env` dan `.env.example`)**: Tambahkan variabel `REDIS_SERVER` pada berkas `.env` dan `.env.example` di dalam folder `backend/` agar seluruh anggota tim mengetahui variabel baru yang wajib diisi saat menjalankan `cp .env.example .env`. Untuk lingkungan pengembangan lokal, arahkan nilainya ke `localhost`.

```env
REDIS_SERVER=localhost
```

3. **Pembuatan Modul `CacheService`**: Buat berkas layanan cache terpusat (misalnya pada `backend/src/cache/redis-service.js` atau di dalam struktur `backend/src/services/cache/` agar selaras dengan konvensi direktori `src/services/` proyek). Di dalam kelas `CacheService`, inisialisasi klien menggunakan fungsi `createClient` dari paket `redis` dengan mengarah ke `process.env.REDIS_SERVER`, pasangkan *error listener* agar galat koneksi Redis tidak menjatuhkan proses Node.js secara diam-diam, lalu panggil `this._client.connect()`.

Agar mudah digunakan oleh layanan `reviews/`, `competitors/`, `expansion/`, maupun `ai/`, kelas `CacheService` wajib menyediakan tiga metode utama dengan kontrak perilaku yang konsisten sebagaimana dirangkum pada tabel berikut.

| Metode `CacheService` | Parameter Masukan | Perilaku & Logika Internal | Nilai Kembalian / Kondisi Error |
| :--- | :--- | :--- | :--- |
| **`set`** | `key`, `value`, `expirationInSecond = 3600` | Menyimpan data yang telah diserialisasi dalam format teks/string ke Redis disertai opsi kedaluwarsa `EX` agar memori tidak penuh oleh data lama. | Mengembalikan status penyimpanan asinkron dari klien Redis. |
| **`get`** | `key` | Mengambil nilai dari Redis berdasarkan `key` menggunakan perintah `get`. | Mengembalikan nilai string jika ada; melempar galat `'Cache tidak ditemukan'` apabila hasil bernilai `null`. |
| **`delete`** | `key` | Menghapus entri cache spesifik dari Redis menggunakan perintah `del` saat terjadi perubahan data. | Mengembalikan jumlah kunci yang berhasil dihapus dari Redis. |

Dengan pola pembungkus ini, perubahan konfigurasi Redis di masa depan—misalnya berpindah dari `localhost` ke server *cloud*—cukup dilakukan melalui variabel lingkungan tanpa menyentuh kode di masing-masing layanan bisnis.

---

## 5. Fase 3: Pola Integrasi Alur Request dan Cache Invalidation

Inti dari keberhasilan implementasi *server-side caching* terletak pada bagaimana layanan Express.js menangani skenario **Cache Miss**, **Cache Hit**, dan **Cache Invalidation**. Tanpa mekanisme *invalidation* yang disiplin, pengguna aplikasi React SPA atau dasbor Streamlit berisiko melihat data analitik usang (*out-of-date*) meskipun data di PostgreSQL sudah diperbarui.

Alur kerja pembacaan data (*read path*) pada layanan seperti `reviews/` atau `competitors/` harus mengutamakan pencarian ke Redis terlebih dahulu sebelum menyentuh PostgreSQL:

1. **Penanganan Cache Hit**: Saat permintaan masuk ke layanan Express.js, sistem memanggil `cacheService.get(key)` dengan kunci yang unik dan deskriptif (misalnya membedakan ID entitas atau parameter filter). Jika data ditemukan di Redis, server langsung mengembalikan data tersebut ke klien tanpa menjalankan *query* ke PostgreSQL maupun memanggil API eksternal.
2. **Penanganan Cache Miss**: Ketika kunci belum tersedia atau sudah kedaluwarsa di Redis, `cacheService.get(key)` akan melempar galat `'Cache tidak ditemukan'`. Layanan menangkap kondisi tersebut sebagai *cache miss*, lalu menjalankan alur normal—mengambil data dari PostgreSQL (lapisan `silver`/`gold`) atau layanan FastAPI/eksternal—dan menyimpannya ke Redis dalam format teks terstruktur melalui `cacheService.set(key, ...)` sebelum mengembalikan respons ke klien.
3. **Penanganan Cache Invalidation**: Pada setiap operasi tulis atau pembaruan data (seperti metode `POST`, `PUT`, `DELETE`, atau selesainya proses sinkronisasi/analisis ulang ulasan), layanan terkait **wajib** memanggil `cacheService.delete(key)` untuk menghapus entri cache yang terdampak. Dengan menghapus kunci lama, permintaan baca berikutnya otomatis mengalami *cache miss* terencana dan mengambil data terbaru dari PostgreSQL.

Selain itu, penting untuk membedakan peran cache di sisi server dan sisi klien pada arsitektur *Lintang Bakso*. Sebagaimana dijelaskan dalam materi *Teknik Caching di RESTful API*, *client-side caching*—baik melalui mekanisme header HTTP seperti `Cache-Control`, `ETag`, dan `Last-Modified` maupun pengelolaan state klien menggunakan `@tanstack/react-query` di `frontend/`—berfungsi menekan jumlah permintaan dari *browser* ke server API, sedangkan Redis berfokus menekan beban dari server Express.js ke database dan layanan eksternal. Menjaga keselarasan TTL di Redis dengan mekanisme *invalidation* di backend memastikan tidak terjadi penumpukan data usang di kedua lapisan tersebut.

---

## 6. Fase 4: Rencana Deployment Produksi dengan Amazon ElastiCache

Saat proyek *Lintang Bakso* siap dideploy ke lingkungan produksi berbasis AWS (menggunakan pola EC2 dan RDS sebagaimana dipraktikkan pada kelas *Belajar Fundamental Back-End dengan JavaScript*), server Redis lokal tidak lagi memadai dan perlu digantikan oleh layanan terkelola **Amazon ElastiCache**. Amazon ElastiCache menyediakan *engine* **Redis OSS** secara *fully managed* sehingga tim tidak perlu mengelola instalasi atau pemeliharaan server *cache* secara manual di dalam EC2.

Implementasi tahap produksi di AWS harus mengikuti urutan pengamanan jaringan dan efisiensi biaya sebagai berikut:

1. **Pengaturan Hak Akses IAM**: Pastikan akun *developer* atau grup IAM terkait memiliki kebijakan **`AmazonElastiCacheFullAccess`** agar dapat mengakses dan membuat *cluster* di konsol Amazon ElastiCache.
2. **Konfigurasi Security Group Khusus Redis**: Pada konsol EC2 bagian *Security Groups*, buat aturan keamanan baru (misalnya `Redis-server-SG`) dengan *Inbound rule* bertipe **`Custom TCP`**, *Port range* **`6379`**, dan *Source* bertipe *Custom* yang diarahkan secara spesifik ke *Security Group* milik *instance* EC2 backend Express.js. Langkah ini memastikan port `6379` tidak terbuka ke publik internet.
3. **Peluncuran Cluster Redis OSS Hemat Biaya**: Pada dashboard Amazon ElastiCache, pilih *engine* **Redis OSS** dengan opsi *deployment* **Node-based cluster** dan metode **Cluster cache** (*Cluster mode: Disabled*). Untuk menjaga pemakaian tetap berada dalam kuota **AWS Free Tier** (750 jam/bulan selama 12 bulan pertama) atau menekan biaya, pilih tipe node **`cache.t3.micro`** atau **`cache.t4g.micro`**—mengingat tipe generasi lama `cache.t2.micro` dapat ditolak pada versi mesin Redis 7.1 di *region* tertentu seperti Sydney (`ap-southeast-2`)—dengan *Number of replicas* **`0`**, serta matikan (*uncheck*) fitur *Multi-AZ*, *Auto-failover*, *Encryption at rest*, *Encryption in transit* (agar koneksi `CacheService` standar tidak ditolak oleh TLS), *Automatic backups*, *Auto upgrade minor versions*, dan *Logs*.
4. **Integrasi Endpoint ke Server Produksi EC2**: Setelah status *cluster* berubah menjadi **Available**, salin **Primary endpoint** dari halaman detail *cluster*—pastikan **tidak menyertakan** akhiran `:6379` karena klien membaca *host* langsung dari variabel `REDIS_SERVER`. Perbarui kode di server EC2 melalui `git pull`, jalankan `npm install`, masukkan nilai endpoint tersebut ke berkas `.env` produksi, lalu muat ulang proses aplikasi agar variabel lingkungan baru terbaca.

```bash
pm2 restart <nama-aplikasi> --update-env
```

Sebagai catatan tata kelola infrastruktur cloud yang ditekankan pada modul akhir kelas, tim wajib memantau masa berlaku *Free Tier* maupun kredit AWS. Apabila proyek atau lingkungan uji coba sudah tidak digunakan lagi setelah masa *capstone* berakhir, segera hentikan atau hapus seluruh layanan AWS yang berjalan—termasuk *cluster* ElastiCache, *instance* EC2, database RDS, *bucket* S3, dan komponen jaringan seperti *Elastic IPs* serta alokasi *VPC IPv4* yang tidak lagi gratis—agar tidak menimbulkan tagihan berkelanjutan.

---

## 7. Daftar Periksa Pengujian dan Kriteria Kesiapan

Sebelum menggabungkan (*merge*) fitur Redis ke cabang utama repositori proyek *Lintang Bakso*, tim pengembang harus memverifikasi bahwa integrasi berjalan stabil tanpa merusak alur aplikasi yang sudah ada. Pengujian dilakukan secara bertahap mulai dari pengecekan kode statis hingga pengujian skenario baca-tulis secara *end-to-end*.

1. **Verifikasi Layanan Lokal**: Jalankan server backend dengan `npm run dev` di port `5000` bersama layanan frontend (port `5173`), FastAPI (port `8000`), dan Streamlit (port `8501`), lalu pastikan tidak ada galat koneksi Redis pada log terminal.
2. **Pengujian Siklus Cache Miss dan Cache Hit**: Kirimkan permintaan baca pertama ke endpoint target dan pastikan data tersimpan di Redis dengan memeriksa kunci menggunakan `GET <key>` melalui CLI; kirimkan permintaan kedua dan pastikan waktu respons lebih cepat tanpa memicu *query* ulang ke PostgreSQL.
3. **Pengujian Cache Invalidation**: Lakukan operasi perubahan data pada entitas terkait, lalu verifikasi melalui CLI bahwa kunci cache lama telah terhapus sehingga permintaan baca berikutnya menyajikan data yang sudah diperbarui.
4. **Pengujian Ketahanan (Graceful Fallback)**: Pastikan *error listener* pada `CacheService` berjalan semestinya dan aplikasi tidak mengalami *crash* total apabila koneksi ke Redis terputus sementara.
5. **Pemeriksaan Kualitas Kode**: Jalankan `npm run lint` di direktori `backend/` untuk memastikan seluruh berkas baru memenuhi standar gaya penulisan kode tim sebelum dilakukan *commit* dan *push* ke repositori.
