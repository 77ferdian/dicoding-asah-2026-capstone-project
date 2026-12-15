const AiService = require('./AiService');
const AiChatRepository = require('./AiChatRepository');
const InvariantError = require('../../exceptions/InvariantError');
const { generateChatFallback } = require('../../utils/geminiClient');

const aiChatRepository = new AiChatRepository();
const VALID_ASPECTS = ['rasa', 'harga', 'pelayanan', 'tempat'];
const VALID_TIME_RANGES = ['all', 'last_week', 'last_month', 'last_year'];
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
    const retryAfterHeader = res.headers?.get ? res.headers.get('retry-after') : null;
    const retryAfterSec = retryAfterHeader ? Number(retryAfterHeader) : null;

    let message =
      (typeof data.detail === 'string' && data.detail) ||
      (typeof data.error === 'string' && data.error) ||
      'Layanan ML FastAPI gagal merespons.';

    if (res.status === 429) {
      message =
        retryAfterSec && Number.isFinite(retryAfterSec)
          ? `Terlalu banyak permintaan AI. Silakan coba lagi dalam ${Math.ceil(retryAfterSec)} detik.`
          : 'Terlalu banyak permintaan AI. Silakan coba lagi beberapa saat.';
    }

    const err = new Error(message);
    err.statusCode = res.status;
    if (retryAfterSec && Number.isFinite(retryAfterSec) && retryAfterSec > 0) {
      err.retryAfter = Math.ceil(retryAfterSec);
    }
    throw err;
  }
  return data;
}

function validateReviewPayload(body) {
  const { text, min_confidence: minConfidenceSnake, minConfidence: minConfidenceCamel } = body || {};
  if (typeof text !== 'string' || !text.trim()) {
    throw new InvariantError('Teks ulasan (text) wajib diisi.');
  }
  const trimmed = text.trim();
  if (trimmed.length < 3) {
    throw new InvariantError('Teks ulasan minimal 3 karakter.');
  }
  if (trimmed.length > 2000) {
    throw new InvariantError('Teks ulasan maksimal 2000 karakter.');
  }

  const rawMinConf = minConfidenceSnake !== undefined ? minConfidenceSnake : minConfidenceCamel;
  const payload = { text: trimmed };

  if (rawMinConf !== undefined && rawMinConf !== null && rawMinConf !== '') {
    const num = Number(rawMinConf);
    if (!Number.isFinite(num) || num < 0 || num > 1) {
      throw new InvariantError('min_confidence harus berupa angka antara 0 dan 1.');
    }
    payload.min_confidence = num;
  }

  return payload;
}

const getMlHealth = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/health', 'GET');
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const getAiMetrics = async (req, res, next) => {
  try {
    const data = await proxyToFastApi('/metrics', 'GET');
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const predictAspect = async (req, res, next) => {
  try {
    const payload = validateReviewPayload(req.body);
    const data = await proxyToFastApi('/predict-aspect', 'POST', payload);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const predictSentiment = async (req, res, next) => {
  try {
    const payload = validateReviewPayload(req.body);
    const data = await proxyToFastApi('/predict-sentiment', 'POST', payload);
    return res.status(200).json({ status: 'success', data });
  } catch (err) {
    return next(err);
  }
};

const summarizeReviews = async (req, res, next) => {
  try {
    const { texts, min_confidence: minConfidenceSnake, minConfidence: minConfidenceCamel } = req.body || {};
    if (!Array.isArray(texts) || texts.length === 0) {
      throw new InvariantError('Daftar ulasan (texts) wajib berupa array minimal 1 teks.');
    }
    if (texts.length > 500) {
      throw new InvariantError('Daftar ulasan maksimal 500 teks sekali kirim.');
    }
    const cleanedTexts = texts.map((t, idx) => {
      if (typeof t !== 'string' || !t.trim()) {
        throw new InvariantError(`Teks ulasan pada baris ke-${idx + 1} tidak boleh kosong.`);
      }
      const s = t.trim();
      if (s.length < 3) {
        throw new InvariantError(`Teks ulasan pada baris ke-${idx + 1} minimal 3 karakter.`);
      }
      if (s.length > 2000) {
        throw new InvariantError(`Teks ulasan pada baris ke-${idx + 1} maksimal 2000 karakter.`);
      }
      return s;
    });

    const rawMinConf = minConfidenceSnake !== undefined ? minConfidenceSnake : minConfidenceCamel;
    const payload = { texts: cleanedTexts };
    if (rawMinConf !== undefined && rawMinConf !== null && rawMinConf !== '') {
      const num = Number(rawMinConf);
      if (!Number.isFinite(num) || num < 0 || num > 1) {
        throw new InvariantError('min_confidence harus berupa angka antara 0 dan 1.');
      }
      payload.min_confidence = num;
    }

    const data = await proxyToFastApi('/summarize', 'POST', payload);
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
    const trimmedQuestion = question.trim();
    if (trimmedQuestion.length < 3) {
      throw new InvariantError('Pertanyaan minimal 3 karakter.');
    }
    if (trimmedQuestion.length > 2000) {
      throw new InvariantError('Pertanyaan maksimal 2000 karakter.');
    }
    if (aspect && !VALID_ASPECTS.includes(aspect)) {
      throw new InvariantError(
        'Aspek harus salah satu dari: rasa, harga, pelayanan, tempat.'
      );
    }
    if (timeRange && !VALID_TIME_RANGES.includes(timeRange)) {
      throw new InvariantError(
        'Rentang waktu (timeRange) harus salah satu dari: all, last_week, last_month, last_year.'
      );
    }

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

const postChatFeedback = async (req, res, next) => {
  try {
    const {
      question,
      intent,
      helpful,
      reason,
      evidence_source: evidenceSourceSnake,
      evidenceSource: evidenceSourceCamel,
      degraded,
      fallback_used: fallbackUsedSnake,
      fallbackUsed: fallbackUsedCamel,
    } = req.body || {};

    if (typeof question !== 'string' || !question.trim()) {
      throw new InvariantError('Pertanyaan (question) wajib diisi untuk feedback.');
    }
    const trimmedQuestion = question.trim();
    if (trimmedQuestion.length < 3 || trimmedQuestion.length > 2000) {
      throw new InvariantError('Panjang pertanyaan harus antara 3 hingga 2000 karakter.');
    }
    if (typeof intent !== 'string' || !intent.trim()) {
      throw new InvariantError('Intent chatbot wajib diisi untuk feedback.');
    }
    if (typeof helpful !== 'boolean') {
      throw new InvariantError('Field helpful wajib berupa boolean (true/false).');
    }

    let cleanedReason = null;
    if (reason !== undefined && reason !== null && String(reason).trim() !== '') {
      cleanedReason = String(reason).trim();
      if (cleanedReason.length > 500) {
        throw new InvariantError('Alasan feedback maksimal 500 karakter.');
      }
    }

    const evidenceSource =
      evidenceSourceSnake !== undefined ? evidenceSourceSnake : evidenceSourceCamel ?? null;
    const fallbackUsed =
      fallbackUsedSnake !== undefined ? Boolean(fallbackUsedSnake) : Boolean(fallbackUsedCamel);

    const data = await proxyToFastApi('/chat/feedback', 'POST', {
      question: trimmedQuestion,
      intent: intent.trim(),
      helpful,
      ...(cleanedReason ? { reason: cleanedReason } : {}),
      ...(evidenceSource ? { evidence_source: String(evidenceSource) } : {}),
      degraded: Boolean(degraded),
      fallback_used: fallbackUsed,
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
  postChatFeedback,
  getChatHistory,
  getMlHealth,
  getAiMetrics,
  predictAspect,
  predictSentiment,
  summarizeReviews,
};
