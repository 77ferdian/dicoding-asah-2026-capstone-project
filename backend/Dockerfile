# syntax=docker/dockerfile:1

# ---------- Build stage ----------
FROM node:20-bookworm-slim AS builder

WORKDIR /app

# Build tools required for native modules (bcrypt)
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 make g++ \
 && rm -rf /var/lib/apt/lists/*

COPY package*.json ./
RUN npm ci

COPY . .

# ---------- Runtime stage ----------
FROM node:20-bookworm-slim AS runner

WORKDIR /app

ENV NODE_ENV=production
ENV PORT=5000
# Redis berjalan lokal di dalam container ini (sidecar via supervisord)
ENV REDIS_SERVER=127.0.0.1
ENV REDIS_PORT=6379

RUN apt-get update \
 && apt-get install -y --no-install-recommends dumb-init wget redis-server supervisor \
 && rm -rf /var/lib/apt/lists/*

COPY redis.conf /etc/redis/lintang.conf
COPY supervisord.conf /etc/supervisor/conf.d/lintang.conf

# Direktori /etc/redis dibuat milik user `redis` dengan mode 2770 oleh paket
# redis-server, sehingga user `node` (pemilik proses redis di supervisord)
# tidak bisa membuka config. Longgarkan izin direktori + file agar bisa dibaca.
RUN chmod 755 /etc/redis \
 && chmod 644 /etc/redis/lintang.conf

COPY package*.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --from=builder /app/src ./src
COPY --from=builder /app/database ./database

# supervisord berjalan sebagai root, anak proses (redis & node) turun ke user `node`
# lewat opsi `user=` di supervisord.conf.

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD wget --no-verbose --tries=1 --spider http://localhost:5000/health || exit 1

ENTRYPOINT ["dumb-init", "--"]
CMD ["supervisord", "-n", "-c", "/etc/supervisor/conf.d/lintang.conf"]
