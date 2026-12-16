# Lintang Bakso — Deploy GCP Free Tier (e2-micro)

> Panduan deploy capstone app ke **Google Cloud Free Tier** (VM e2-micro, 1 GB RAM, swap 2 GB).
> **Baca sebelum mulai:** image total ~2.6 GB → perlu swap. ghcr.io gratis unlimited untuk public image.

---

## 1. Prasyarat

- Akun Google Cloud dengan **billing aktif** (wajib untuk Compute Engine)
- `gcloud` CLI terpasang & login (`gcloud auth login`)
- `gh` login (untuk push ke ghcr.io — sudah terpasang di lokal)
- Repo sudah punya Dockerfile + `docker-compose.yml` + `docker-compose.prod.yml`

---

## 2. Konfigurasi cepat (lokal)

```bash
# Di root project
cp .env.prod.example .env.prod
# EDIT .env.prod:
#   - PGPASSWORD: password Postgres kuat (min 12 char)
#   - GEMINI_API_KEY, GOOGLE_PLACES_API_KEY, APIFY_API_TOKEN: isi asli
#   - ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY: 32+ char random
#   - VITE_GOOGLE_MAPS_API_KEY: key Google Maps (wajib, dibilang di GCP Console referrer http://<VM-IP>/*)
```

---

## 3. Jalankan script deploy

```bash
chmod +x deploy-gcp.sh
./deploy-gcp.sh
```

Script akan tanya konfirmasi tiap langkah:
1. Enable APIs (compute, artifactregistry)
2. Build image lokal → tag & push ke `ghcr.io/<user>/lintang-bakso-<svc>:latest`
3. Buat VM e2-micro (zona free tier, COS, 30 GB disk, swap 2 GB)
4. Copy `docker-compose.prod.yml` + `.env.prod` ke VM
5. `docker compose pull && up -d` di VM
6. (Opsional) Restore DB dump ke Postgres VM
7. Buka firewall HTTP/HTTPS

---

## 4. Verifikasi

```bash
# Cek VM IP
VM_IP=$(gcloud compute instances describe lintang-bakso --zone=asia-southeast2-a --format='value(networkInterfaces[0].accessConfigs[0].natIP)')
echo "Frontend: http://$VM_IP/"
echo "Dashboard: http://$VM_IP/dashboard/"
echo "GenAI API: http://$VM_IP:8000/docs  # port 8000 perlu firewall jika dibuka"
```

**Cek log:**
```bash
gcloud compute ssh lintang-bakso -- docker logs lintang-bakso-frontend --tail 20
gcloud compute ssh lintang-bakso -- docker logs lintang-bakso-backend --tail 20
gcloud compute ssh lintang-bakso -- docker logs lintang-bakso-streamlit --tail 20
```

---

## 5. Catatan penting

| Komponen | Detail |
|---|---|
| **RAM** | e2-micro = 1 GB. Image total ~2.6 GB. **Swap 2 GB wajib** (script sudah buat). |
| **Google Maps** | `VITE_GOOGLE_MAPS_API_KEY` di `.env.prod` → referrer `http://<VM-IP>/*` di GCP Console → APIs & Services → Credentials. |
| **DB** | Dump lokal (`/tmp/opencode/lintang_bakso_db.dump`, 7.4 MB) di-restore ke VM via `pg_restore`. |
| **Registry** | ghcr.io gratis unlimited public. Jika mau Artifact Registry GCP: butuh billing, storage 0.5 GB free (image kita 2.6 GB → bayar). |
| **Pipeline** | `docker compose --env-file .env.prod -f docker-compose.prod.yml run --rm pipeline <args>` untuk menjalankan ETL on-demand. |

---

## 6. Cleanup (biaya)

```bash
# Stop VM (tetap bayar disk)
gcloud compute instances stop lintang-bakso --zone=asia-southeast2-a

# Hapus semua (hapus VM, disk, image registry)
gcloud compute instances delete lintang-bakso --zone=asia-southeast2-a
gcloud compute disks delete lintang-bakso --zone=asia-southeast2-a
# ghcr.io: hapus package di GitHub Packages UI
```

---

## 7. Troubleshooting

| Gejala | Penyebab | Solusi |
|---|---|---|
| Container OOM / crash | RAM 1 GB kurang | Swap sudah 2 GB? Cek `free -h` di VM. |
| Streamlit 502 | Postgres belum siap | `depends_on: postgres condition: service_healthy` sudah ada; cek log postgres. |
| Peta Google Maps kosong (grey) | API key referrer salah | Tambah `http://<VM-IP>/*` di GCP Console → Credentials. |
| Login gagal 500 | Redis sidecar error | Cek `docker logs lintang-bakso-backend` → `redis-cli ping` di container. |
| Image pull denied | ghcr.io private | Public image → pull anonim OK. Jika private: `docker login ghcr.io` di VM. |

---

## 8. Struktur file deploy

| File | Fungsi |
|---|---|
| `deploy-gcp.sh` | Script utama (interaktif, build/push/create VM/up) |
| `docker-compose.prod.yml` | Override prod: image dari registry, env dari `.env.prod` |
| `.env.prod.example` | Template env produksi (copy ke `.env.prod`, isi rahasia asli) |
| `docker-compose.yml` | Base compose (digunakan lokal) |
| `.gitignore` | `.env.prod` di-ignore, `.env.prod.example` di-track |

---

## 9. Referensi

- GCP Free Tier: https://cloud.google.com/free/docs/free-cloud-features
- ghcr.io: https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry
- Docker Compose production: https://docs.docker.com/compose/production/