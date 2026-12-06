const AiService = require('./AiService');
const InvariantError = require('../../exceptions/InvariantError');

const VALID_ASPECTS = ['rasa', 'harga', 'pelayanan', 'tempat'];
const FASTAPI_ML_URL = process.env.FASTAPI_ML_URL || 'http://localhost:8000';
const FASTAPI_API_KEY = process.env.FASTAPI_API_KEY || '';

async function proxyToFastApi(path, method = 'GET', body = null) {
  const headers = { 'Content-Type': 'application/json' };
  if (FASTAPI_API_KEY) {
    headers['X-API-Key'] = FASTAPI_API_KEY;
  }

  const res = await fetch(`${FASTAPI_ML_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  const data = await res.json();
  if (!res.ok) {
    const err = new Error(data.detail || 'Layanan ML FastAPI gagal merespons.');
    err.statusCode = res.status;
    throw err;
  }
  return data;
}

const getMlHealth = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/health', 'GET');
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const predictAspect = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/predict-aspect', 'POST', req.body);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const predictSentiment = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/predict-sentiment', 'POST', req.body);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const summarizeReviews = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/summarize', 'POST', req.body);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const postInsights = async (req, res, next) => {
  try {
    const { aspect, timeRange } = req.body || {};

    if (aspect && !VALID_ASPECTS.includes(aspect)) {
      throw new InvariantError(
        'Aspek harus salah satu dari: rasa, harga, pelayanan, tempat.'
      );
    }

    const data = await AiService.generateInsights({ aspect, timeRange });

    return res.status(200).json({
      status: 'success',
      data,
    });
  } catch (err) {
    return next(err);
  }
};

module.exports = {
  postInsights,
  getMlHealth,
  predictAspect,
  predictSentiment,
  summarizeReviews,
};
