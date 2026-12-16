# Lintang Bakso — Deploy GCP Free Tier (e2-micro)
# Jalankan: chmod +x deploy-gcp.sh && ./deploy-gcp.sh

set -euo pipefail

# ============================== KONFIGURASI (UBAH SESUAI KEBUTUHAN) ==============================
PROJECT_ID="${PROJECT_ID:-}"          # isi via env atau di prompt
ZONE="${ZONE:-asia-southeast2-a}"     # free tier: us-central1, us-east1, us-west1, asia-southeast2-a
VM_NAME="${VM_NAME:-lintang-bakso}"
REGISTRY="${REGISTRY:-ghcr.io}"       # ghcr.io | us-docker.pkg.dev/${PROJECT_ID}/<repo> | docker.io
GH_NAMESPACE="${GH_NAMESPACE:-abanggga}"  # user/org di GHCR
MACHINE_TYPE="${MACHINE_TYPE:-e2-micro}"
DISK_SIZE="${DISK_SIZE:-30GB}"
SWAP_SIZE="${SWAP_SIZE:-2G}"
# =================================================================================================

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
COMPOSE_FILE="${ROOT_DIR}/docker-compose.prod.yml"
ENV_FILE="${ROOT_DIR}/.env.prod"

# ---------------------------------------------------------------
info()  { echo -e "\033[1;34m[INFO]\033[0m  $*"; }
warn()  { echo -e "\033[1;33m[WARN]\033[0m  $*"; }
error() { echo -e "\033[1;31m[ERROR]\033[0m $*"; exit 1; }
ask()   { read -rp "$1 [y/N] " ans; [[ "${ans,,}" == "y" ]]; }

# ---------------------------------------------------------------
require_cmd() { command -v "$1" >/dev/null 2>&1 || error "Butuh '$1' tapi tidak ditemukan. Pasang dulu."; }
require_cmd docker
require_cmd gcloud
require_cmd jq

# ---------------------------------------------------------------
if [[ -z "$PROJECT_ID" ]]; then
  read -rp "GCP Project ID: " PROJECT_ID
  [[ -n "$PROJECT_ID" ]] || error "Project ID wajib diisi"
fi

info "Project: $PROJECT_ID | Zone: $ZONE | VM: $VM_NAME | Registry: $REGISTRY"

# ---------------------------------------------------------------
# 1. Enable APIs
if ask "Enable APIs yang dibutuhkan? (compute, artifactregistry, containerregistry)"; then
  info "Mengaktifkan APIs..."
  gcloud services enable \
    compute.googleapis.com \
    artifactregistry.googleapis.com \
    containerregistry.googleapis.com \
    --project="$PROJECT_ID"
fi

# ---------------------------------------------------------------
# 2. Build & Push images
info "Build image lokal..."
cd "$ROOT_DIR"
docker compose build frontend backend genai streamlit pipeline

# Ambil REGISTRY / GH_NAMESPACE dari .env.prod bila tersedia
if [[ -f "$ENV_FILE" ]]; then
  set -a; source "$ENV_FILE"; set +a
fi
REGISTRY="${REGISTRY:-ghcr.io}"
GH_NAMESPACE="${GH_NAMESPACE:-abanggga}"

if ask "Tag & push ke $REGISTRY/$GH_NAMESPACE/lintang-bakso-<svc>:latest ?"; then
  for svc in frontend backend genai streamlit pipeline; do
    IMG="${REGISTRY}/${GH_NAMESPACE}/lintang-bakso-${svc}:latest"
    info "Tag $svc -> $IMG"
    docker tag "dicoding-asah-2026-capstone-project-${svc}:latest" "$IMG" 2>/dev/null \
      || warn "Image $svc belum ada, skip"
    docker push "$IMG" 2>/dev/null || warn "Push $svc gagal, cek login registry"
  done
fi

# ---------------------------------------------------------------
# 3. Buat .env.prod kalau belum ada
if [[ ! -f "$ENV_FILE" ]]; then
  warn "File $ENV_FILE tidak ditemukan. Saya copy dari .env.prod.example..."
  cp "${ROOT_DIR}/.env.prod.example" "$ENV_FILE"
  warn "EDIT $ENV_FILE SEKARANG (password DB strong, API key asli, dsb) lalu jalankan script lagi."
  exit 0
fi

# ---------------------------------------------------------------
# 4. Siapkan VM (e2-micro + swap)
if ask "Buat/Update VM $VM_NAME di $ZONE (e2-micro, 30GB, COS, swap 2GB)?"; then
  info "Membuat VM..."
  gcloud compute instances create "$VM_NAME" \
    --project="$PROJECT_ID" \
    --zone="$ZONE" \
    --machine-type="$MACHINE_TYPE" \
    --image-family=cos-stable \
    --image-project=cos-cloud \
    --boot-disk-size="$DISK_SIZE" \
    --boot-disk-type=pd-balanced \
    --tags=http-server,https-server \
    --metadata=startup-script="#!/bin/bash
      # install docker compose plugin
      apt-get update && apt-get install -y docker-compose-plugin
      # swap ${SWAP_SIZE}
      fallocate -l ${SWAP_SIZE} /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
      echo '/swapfile none swap sw 0 0' >> /etc/fstab
    " \
    --scopes=https://www.googleapis.com/auth/cloud-platform \
    2>/dev/null || warn "VM sudah ada, lanjut..."
fi

# ---------------------------------------------------------------
# 5. Copy compose + env ke VM
if ask "Copy docker-compose.prod.yml dan .env.prod ke VM?"; then
  info "Menyalin file ke VM..."
  gcloud compute scp \
    --project="$PROJECT_ID" --zone="$ZONE" \
    "$COMPOSE_FILE" "$ENV_FILE" \
    "$VM_NAME:/home/$(gcloud config get-value account | cut -d@ -f1)/"
fi

# ---------------------------------------------------------------
# 6. Pull & up di VM
if ask "Pull image & docker compose up -d di VM?"; then
  info "Menjalankan di VM..."
  gcloud compute ssh "$VM_NAME" \
    --project="$PROJECT_ID" --zone="$ZONE" \
    --command="cd ~ && docker compose --env-file .env.prod -f docker-compose.prod.yml pull && docker compose --env-file .env.prod -f docker-compose.prod.yml up -d"
fi

# ---------------------------------------------------------------
# 7. Restore DB dump (opsional, file lokal)
DUMP_LOCAL="${ROOT_DIR}/../tmp/opencode/lintang_bakso_db.dump"
if [[ -f "$DUMP_LOCAL" ]] && ask "Restore DB dump (${DUMP_LOCAL}) ke VM?"; then
  info "Mengirim dump ke VM..."
  gcloud compute scp --project="$PROJECT_ID" --zone="$ZONE" "$DUMP_LOCAL" "$VM_NAME:/tmp/lintang_bakso_db.dump"
  info "Restore ke Postgres..."
  gcloud compute ssh "$VM_NAME" \
    --project="$PROJECT_ID" --zone="$ZONE" \
    --command="gunzip -c /tmp/lintang_bakso_db.dump | docker exec -i lintang-bakso-postgres pg_restore -U lintang_admin -d lintang_bakso_db --clean --if-exists --no-owner --no-privileges"
fi

# ---------------------------------------------------------------
# 8. Verifikasi
info "Verifikasi cepat..."
VM_IP=$(gcloud compute instances describe "$VM_NAME" --project="$PROJECT_ID" --zone="$ZONE" --format='value(networkInterfaces[0].accessConfigs[0].natIP)')
info "VM IP: $VM_IP"
info "Akses: http://$VM_IP/  (frontend via nginx :80)"
info "Dashboard: http://$VM_IP/dashboard/  (Streamlit via proxy)"
info "API GenAI: http://$VM_IP:8000/docs  (jika port 8000 dibuka firewall)"

if ask "Buka firewall HTTP/HTTPS (port 80, 443)?"; then
  gcloud compute firewall-rules create allow-http-https \
    --project="$PROJECT_ID" \
    --allow=tcp:80,tcp:443 \
    --target-tags=http-server,https-server \
    --direction=INGRESS \
    --source-ranges=0.0.0.0/0 \
    --description="Allow HTTP/HTTPS for Lintang Bakso" \
    2>/dev/null || warn "Rule sudah ada"
fi

info "SELESAI. Cek http://$VM_IP/"
info "Catatan: Google Maps API key di .env.prod (VITE_GOOGLE_MAPS_API_KEY) harus"
info "diizinkan referrer http://$VM_IP/* di Google Cloud Console agar peta jalan."
