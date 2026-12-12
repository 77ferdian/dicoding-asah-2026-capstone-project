const AiService = require('./AiService');
const AiChatRepository = require('./AiChatRepository');
const InvariantError = require('../../exceptions/InvariantError');
const { generateChatFallback } = require('../../utils/geminiClient');

const aiChatRepository = new AiChatRepository();
const VALID_ASPECTS = ['rasa', 'harga', 'pelayanan', 'tempat'];
const FASTAPI_ML_URL = process.env.FASTAPI_ML_URL || 'http://localhost:8000';
const FASTAPI_API_KEY = process.env.FASTAPI_API_KEY || '';

async function proxyToFastApi(path, method = 'GET', body = null) {
  const headers = { 'Content-Type': 'application/json' };
  if (FASTAPI_API_KEY) {
    headers['X-API-Key'] = FASTAPI_API_KEY;
  }

  let res;
  try {
    res = await fetch(`${FASTAPI_ML_URL}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(30000),
    });
  } catch {
    const serviceErr = new Error('Layanan AI (FastAPI) sedang tidak tersedia.');
    serviceErr.statusCode = 503;
    throw serviceErr;
  }

  let data = {};
  try {
    data = await res.json();
  } catch {
    data = {};
  }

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

const postChat = async (req, res, next) => {
  try {
    const { question, aspect, timeRange } = req.body || {};

    if (typeof question !== 'string' || !question.trim()) {
      throw new InvariantError('Pertanyaan (question) wajib diisi.');
    }
    if (question.trim().length > 1000) {
      throw new InvariantError('Pertanyaan maksimal 1000 karakter.');
    }
    if (aspect && !VALID_ASPECTS.includes(aspect)) {
      throw new InvariantError(
        'Aspek harus salah satu dari: rasa, harga, pelayanan, tempat.'
      );
    }

    const trimmedQuestion = question.trim();
    let data;
    try {
      data = await proxyToFastApi('/chat', 'POST', {
        question: trimmedQuestion,
        ...(aspect ? { aspect } : {}),
        ...(timeRange ? { timeRange } : {}),
      });
    } catch (proxyErr) {
      if (proxyErr.statusCode === 503 && (process.env.LLM_API_KEY || process.env.GEMINI_API_KEY)) {
        data = await generateChatFallback({
          question: trimmedQuestion,
          aspect: aspect || null,
          timeRange: timeRange || 'all',
        });
      } else {
        throw proxyErr;
      }
    }

    await aiChatRepository.saveTurn({
      userId: req.userId,
      question: trimmedQuestion,
      aspect: aspect || null,
      timeRange: timeRange || null,
      responseData: data,
    });

    return res.status(200).json({
      status: 'success',
      data,
    });
  } catch (err) {
    return next(err);
  }
};

const getChatHistory = async (req, res, next) => {
  try {
    const history = await aiChatRepository.getHistoryByUser(req.userId, 30);
    return res.status(200).json({
      status: 'success',
      data: history,
    });
  } catch (err) {
    return next(err);
  }
};

module.exports = {
  postInsights,
  postChat,
  getChatHistory,
  getMlHealth,
  predictAspect,
  predictSentiment,
  summarizeReviews,
};
