const jwt = require('jsonwebtoken');
const InvariantError = require('../exceptions/InvariantError');

const DEFAULT_ACCESS_TOKEN_AGE = 900; // 15 menit
const DEFAULT_REFRESH_TOKEN_AGE = 604800; // 7 hari (7 * 24 * 3600 detik)

const tokenManager = {
  generateAccessToken: (payload) =>
    jwt.sign(payload, process.env.ACCESS_TOKEN_KEY, {
      expiresIn: parseInt(process.env.ACCESS_TOKEN_AGE, 10) || DEFAULT_ACCESS_TOKEN_AGE,
    }),

  generateRefreshToken: (payload) =>
    jwt.sign(payload, process.env.REFRESH_TOKEN_KEY, {
      expiresIn: parseInt(process.env.REFRESH_TOKEN_AGE, 10) || DEFAULT_REFRESH_TOKEN_AGE,
    }),

  verifyRefreshToken: (token) => {
    try {
      return jwt.verify(token, process.env.REFRESH_TOKEN_KEY);
    } catch (err) {
      if (err && err.name === 'TokenExpiredError') {
        const expiredErr = new InvariantError(
          'Refresh token telah kedaluwarsa. Silakan login kembali.'
        );
        expiredErr.expired = true;
        throw expiredErr;
      }
      throw new InvariantError('Refresh token tidak valid.');
    }
  },
};

module.exports = tokenManager;
