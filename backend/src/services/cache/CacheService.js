const redis = require('redis');

/**
 * Server-side caching menggunakan Redis / Memurai dengan graceful fallback.
 * Jika Redis belum berjalan, operasi cache tidak menyebabkan error/crash pada aplikasi.
 */
class CacheService {
  constructor() {
    const host = process.env.REDIS_SERVER || 'localhost';
    const port = parseInt(process.env.REDIS_PORT, 10) || 6379;

    this._available = false;
    this._warned = false;
    this._connecting = null;

    this._client = redis.createClient({
      socket: {
        host,
        port,
        connectTimeout: 1500,
        reconnectStrategy: false,
      },
    });

    this._client.on('error', (err) => {
      this._available = false;
      if (!this._warned) {
        this._warned = true;
        console.warn(`⚠️ Redis/Memurai tidak tersedia (${err.code || err.message}). Berjalan tanpa Redis cache.`);
      }
    });

    this._client.on('ready', () => {
      this._available = true;
      this._warned = false;
      console.log(`✅ Redis cache terhubung di ${host}:${port}`);
    });
  }

  async _ensureConnected() {
    if (this._available && this._client.isOpen) return true;
    if (this._warned && !this._client.isOpen) return false;

    if (!this._connecting) {
      this._connecting = this._client
        .connect()
        .then(() => {
          this._available = true;
          return true;
        })
        .catch(() => {
          this._available = false;
          return false;
        })
        .finally(() => {
          this._connecting = null;
        });
    }

    return this._connecting;
  }

  isAvailable() {
    return this._available && this._client.isOpen;
  }

  async set(key, value, expirationInSecond = 3600) {
    const ok = await this._ensureConnected();
    if (!ok) return false;
    try {
      await this._client.set(key, String(value), { EX: expirationInSecond });
      return true;
    } catch {
      return false;
    }
  }

  async get(key) {
    const ok = await this._ensureConnected();
    if (!ok) {
      throw new Error('Cache tidak ditemukan');
    }
    const result = await this._client.get(key);
    if (result === null) {
      throw new Error('Cache tidak ditemukan');
    }
    return result;
  }

  async delete(key) {
    const ok = await this._ensureConnected();
    if (!ok) return 0;
    try {
      return await this._client.del(key);
    } catch {
      return 0;
    }
  }

  async disconnect() {
    if (this._client.isOpen) {
      await this._client.quit();
    }
    this._available = false;
  }
}

const cacheService = new CacheService();

module.exports = { CacheService, cacheService };
