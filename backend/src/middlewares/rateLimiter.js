/**
 * In-memory sliding-window rate limiter per IP / authenticated user.
 */
function createRateLimiter({
  windowMs = 60000,
  max = 15,
  message = 'Terlalu banyak permintaan. Coba lagi beberapa saat.',
} = {}) {
  const hits = new Map();

  return (req, res, next) => {
    const key = req.userId ? `user:${req.userId}` : `ip:${req.ip || 'unknown'}`;
    const now = Date.now();
    const record = hits.get(key);

    if (!record || now > record.resetAt) {
      hits.set(key, { count: 1, resetAt: now + windowMs });
      return next();
    }

    if (record.count >= max) {
      const retryAfterSec = Math.max(1, Math.ceil((record.resetAt - now) / 1000));
      res.setHeader('Retry-After', String(retryAfterSec));
      return res.status(429).json({
        status: 'fail',
        message,
        retryAfterSeconds: retryAfterSec,
      });
    }

    record.count += 1;
    return next();
  };
}

module.exports = { createRateLimiter };
