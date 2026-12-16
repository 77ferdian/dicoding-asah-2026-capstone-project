# 07 — Deployment AWS Free Tier dengan Docker & Docker Compose

**Target:** AWS EC2 Free Tier (`t2.micro` / `t3.micro`, RAM 1 GB, Ubuntu 22.04/24.04 LTS) + AWS RDS PostgreSQL 15  
**Alternatif dari:** [06-deployment-aws.md](./06-deployment-aws.md) (setup non-Docker dengan PM2 + venv)

---

## Arsitektur Container

```
Internet (Port 80/443)
   │
   ▼
┌───────────────────────────────────────────────────────────┐
│ AWS EC2 (t2.micro / t3.micro — 1 GB RAM + 2 GB Swap)      │
│                                                           │
│  ┌─────────────────────────────────────────────────────┐  │
│  │ Docker Compose Internal Network                     │  │
│  │                                                     │  │
│  │  frontend (Nginx, port 80)                          │  │
│  │     └── /api/* ──► backend:5000 (Express.js)        │  │
│  │                       ├──► ml-service:8000 (FastAPI)│  │
│  │                       └──► Gemini API (eksternal)   │  │
│  └──────────────────────────┬──────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────┘
                              │ Port 5432 (Security Group)
                              ▼
                   AWS RDS PostgreSQL 15
```

### File Docker di Repositori
- `gen-ai/Dockerfile` & `gen-ai/.dockerignore` — Python 3.11 + FastAPI + model TF-IDF/LinearSVC (`~2.6 MB`).
- `frontend/Dockerfile`, `frontend/.dockerignore` & `frontend/nginx.conf` — multi-stage build Vite + Nginx reverse proxy.
- `docker-compose.yml` — orkestrasi semua container dengan batas memori (`mem_limit`) agar aman di RAM 1 GB.
- `backend/Dockerfile` & `backend/.dockerignore` — `node:20-slim` + Express.js (port `5000`).

---

## Catatan Keamanan RAM 1 GB (AWS Free Tier)

1. **Model ML aman untuk 1 GB RAM:** Keempat model `.joblib` di `gen-ai/models/` berukuran total ~2.6 MB (bukan IndoBERT/PyTorch). Pemakaian RAM runtime container `ml-service` berkisar ~120–220 MB.
2. **Gunakan 1 worker Uvicorn:** Jangan tambahkan `--workers 2` atau lebih karena akan menduplikasi proses Python + `scikit-learn` di RAM.
3. **Wajib tambah Swap 2 GB di EC2:** Agar proses `docker compose build` (`npm run build` Vite & `pip install`) tidak terkena *Out of Memory* (OOM).
4. **PostgreSQL tetap di AWS RDS:** Jangan menjalankan database PostgreSQL di dalam EC2 yang sama.

---

## 1. Catatan Service `backend`

- `backend/Dockerfile` menggunakan `node:20-slim` (bukan Alpine) agar dependency native `bcrypt` terinstal lancar tanpa perlu compiler tambahan.
- `AiController.js` pada `backend` sudah terhubung ke `/predict-aspect`, `/predict-sentiment`, dan `/summarize` menggunakan `FASTAPI_ML_URL` dan header `X-API-Key` dari `FASTAPI_API_KEY`.
- `dbPool.js` otomatis mengaktifkan `ssl: { rejectUnauthorized: false }` untuk AWS RDS saat `NODE_ENV=production`.

---

## 2. Konfigurasi AWS EC2 & Security Groups

1. **Launch EC2:**
   - **AMI:** Ubuntu Server 22.04 LTS atau 24.04 LTS
   - **Instance Type:** `t2.micro` / `t3.micro` (Free Tier)
   - **Storage:** 20–30 GB `gp3`
2. **Security Group EC2 (`web-app-sg`):**
   - `HTTP` (TCP 80) → `0.0.0.0/0`
   - `HTTPS` (TCP 443) → `0.0.0.0/0` (opsional jika memakai domain + SSL)
   - `SSH` (TCP 22) → `{IP Anda}/32`
   - *Port `8000` dan `5000` **tidak** perlu dibuka ke publik karena hanya berkomunikasi di jaringan internal Docker.*
3. **Security Group RDS (`database-sg`):**
   - `PostgreSQL` (TCP 5432) → Source: `web-app-sg`.

---

## 3. Setup di EC2 (via SSH)

### A. Tambah Swap 2 GB
```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
free -h
```

### B. Install Docker & Docker Compose Plugin
```bash
sudo apt update && sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker $USER
```
Logout lalu SSH ulang agar user bisa menjalankan `docker` tanpa `sudo`.

### C. Clone Repo & Siapkan Environment Variables
```bash
git clone <URL-REPO-ANDA>
cd dicoding-asah-2026-capstone-project
```

Buat `gen-ai/.env`:
```env
API_KEY=ganti_dengan_api_key_rahasia_panjang
```

Buat `backend/.env`:
```env
NODE_ENV=production
PGHOST=<RDS-ENDPOINT>
PGPORT=5432
PGDATABASE=lintang_bakso_db
PGUSER=lintang_admin
PGPASSWORD=<PASSWORD-RDS>
FASTAPI_ML_URL=http://ml-service:8000
FASTAPI_API_KEY=ganti_dengan_api_key_rahasia_panjang
GEMINI_API_KEY=<GEMINI-KEY>
ACCESS_TOKEN_KEY=<MIN-32-CHAR-SECRET>
REFRESH_TOKEN_KEY=<MIN-32-CHAR-SECRET>
```

### D. Build & Jalankan Container
```bash
docker compose build
docker compose up -d
```

---

## 4. Verifikasi & Perintah Operasional

```bash
# Cek status container
docker compose ps

# Cek log masing-masing service
docker compose logs -f ml-service
docker compose logs -f frontend

# Test healthcheck ML API dari dalam container
docker compose exec ml-service python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read().decode())"
```

Buka `http://<EC2-PUBLIC-IP>` di browser untuk memastikan frontend tampil.

### Update Kode Baru
```bash
git pull
docker compose up -d --build
docker image prune -f
```
