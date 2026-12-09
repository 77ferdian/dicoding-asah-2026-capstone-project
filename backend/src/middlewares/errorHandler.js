const ClientError = require('../exceptions/ClientError');

const errorHandler = (err, req, res, next) => {
  if (err instanceof ClientError) {
    return res.status(err.statusCode).json({
      status: 'fail',
      message: err.message,
    });
  }

  // Handle JSON syntax error from express.json()
  if (err.type === 'entity.parse.failed' || err instanceof SyntaxError) {
    return res.status(400).json({
      status: 'fail',
      message: 'Format JSON pada request tidak valid.',
    });
  }

  const statusCode = err.statusCode || err.status;
  if (statusCode && statusCode >= 400 && statusCode < 500) {
    return res.status(statusCode).json({
      status: 'fail',
      message: err.message || 'Permintaan tidak valid.',
    });
  }

  if (statusCode === 503) {
    return res.status(503).json({
      status: 'error',
      message: err.message || 'Layanan AI sedang tidak tersedia. Coba lagi nanti.',
    });
  }

  console.error(err.message || err);
  return res.status(500).json({
    status: 'error',
    message: 'Terjadi kesalahan pada server.',
  });
};

module.exports = errorHandler;
