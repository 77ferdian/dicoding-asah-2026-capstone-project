import axios from 'axios';
import { getAccessToken, setTokens, clearTokens } from './auth';
import { mockSummary, mockCompetitors, mockAiInsights } from '../data/mockData';

// Default ke mock mode jika VITE_USE_MOCK bernilai 'true' atau belum disetel (undefined saat dev tanpa backend)
const isMockMode = import.meta.env.VITE_USE_MOCK === 'true' || import.meta.env.VITE_USE_MOCK === undefined;

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:5000',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 10000,
});

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    // Tangani 401 Unauthorized dengan refresh token
    if (error.response?.status === 401 && !error.config._retry) {
      error.config._retry = true;
      try {
        const refreshToken = localStorage.getItem('refreshToken');
        if (refreshToken) {
          const refreshRes = await axios.put(
            `${import.meta.env.VITE_API_URL || 'http://localhost:5000'}/authentications`,
            { refreshToken }
          );
          const newAccessToken = refreshRes.data.data.accessToken;
          setTokens({ accessToken: newAccessToken });
          error.config.headers.Authorization = `Bearer ${newAccessToken}`;
          return api.request(error.config);
        }
      } catch (refreshErr) {
        clearTokens();
        if (window.location.pathname !== '/login') {
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(error);
  }
);

// Wrapper API yang mendukung fallback mock data
export const apiClient = {
  async getSummary(params = {}) {
    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 350));
      let filtered = JSON.parse(JSON.stringify(mockSummary));
      if (params.aspect && filtered.aspectBreakdown[params.aspect]) {
        const asp = filtered.aspectBreakdown[params.aspect];
        filtered.totalReviews = asp.total;
        filtered.positive = asp.positive;
        filtered.negative = asp.negative;
        filtered.positivePercentage = Number(((asp.positive / asp.total) * 100).toFixed(1));
      }
      return { status: 'success', data: filtered };
    }
    try {
      const res = await api.get('/reviews/summary', { params });
      return res.data;
    } catch (err) {
      console.warn('API /reviews/summary failed, using mock data fallback:', err.message);
      return { status: 'success', data: mockSummary };
    }
  },

  async getBenchmarking() {
    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 400));
      return { status: 'success', data: mockCompetitors };
    }
    try {
      const res = await api.get('/competitors/benchmarking');
      return res.data;
    } catch (err) {
      console.warn('API /competitors/benchmarking failed, using mock data fallback:', err.message);
      return { status: 'success', data: mockCompetitors };
    }
  },

  async generateAiInsights(payload = {}) {
    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 1200));
      return { status: 'success', data: mockAiInsights };
    }
    try {
      const res = await api.post('/ai/insights', payload, { timeout: 30000 });
      return res.data;
    } catch (err) {
      console.warn('API /ai/insights failed, using mock data fallback:', err.message);
      return { status: 'success', data: mockAiInsights };
    }
  },

  _mockLogin(credentials) {
    if (
      credentials.username === 'owner_lintang' &&
      credentials.password === 'secret_password123'
    ) {
      const dummy = {
        accessToken: 'mock_jwt_access_token_' + Date.now(),
        refreshToken: 'mock_jwt_refresh_token_' + Date.now(),
      };
      setTokens(dummy);
      localStorage.setItem('userFullName', 'Pemilik Lintang Bakso');
      localStorage.setItem('username', credentials.username);
      return { status: 'success', data: dummy };
    }
    throw new Error('Nama pengguna atau kata sandi salah.');
  },

  async login(credentials) {
    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 400));
      return this._mockLogin(credentials);
    }
    try {
      const res = await api.post('/authentications', credentials);
      if (res.data?.data) {
        setTokens(res.data.data);
        localStorage.setItem('username', credentials.username);
      }
      return res.data;
    } catch (err) {
      if (!err.response) {
        throw new Error(
          'Server backend tidak dapat dihubungi. Pastikan server backend (port 5000) sedang berjalan.'
        );
      }
      const message =
        err.response?.data?.message ||
        err.message ||
        'Login gagal. Periksa username dan password Anda.';
      throw new Error(message);
    }
  },

  async logout() {
    if (isMockMode) {
      clearTokens();
      return { status: 'success' };
    }
    try {
      const refreshToken = localStorage.getItem('refreshToken');
      if (refreshToken) {
        await api.delete('/authentications', { data: { refreshToken } });
      }
    } catch (err) {
      console.warn('Backend logout failed or offline:', err.message);
    } finally {
      clearTokens();
    }
    return { status: 'success' };
  },

  async sendChatMessage({ question, aspect, timeRange } = {}) {
    const trimmed = String(question || '').trim();
    const mockReply = () => ({
      status: 'success',
      data: {
        intent: 'tanya_sentimen',
        answer:
          'Berdasarkan ringkasan ulasan Lintang Bakso, aspek Rasa (82% positif) dan Pelayanan (78% positif) menjadi keunggulan utama, sementara porsi harga dan kapasitas parkir saat jam makan siang perlu diperhatikan.',
        executiveSummary:
          'Mayoritas pelanggan memuji kelezatan kuah kaldu dan kecepatan penyajian staf. Keluhan minor berpusat pada antrean saat akhir pekan.',
        actionableRecommendations: [
          'Pertahankan konsistensi rasa kuah dan tambah varian paket hemat.',
          'Atur alur antrean kasir pada jam sibuk makan siang (12.00–13.30).',
          'Tambahkan penunjuk area parkir agar pelanggan baru lebih nyaman.',
        ],
        evidence: [
          {
            usaha: 'Lintang Bakso',
            ulasan: 'Bakso uratnya empuk, kuahnya gurih banget dan pelayanan cepat.',
            sentimen: 'positive',
            aspek: ['rasa', 'pelayanan'],
          },
        ],
        evidence_source: 'semantic_chroma',
        degraded: false,
        warnings: [],
        fallback_used: false,
        suggested_questions: [
          'Bagaimana sentimen pelanggan soal harga?',
          'Aspek apa yang paling banyak dikeluhkan?',
          'Bandingkan Lintang Bakso dengan kompetitor sekitar.',
        ],
        cached: false,
      },
    });

    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 600));
      return mockReply();
    }

    try {
      const res = await api.post(
        '/ai/chat',
        {
          question: trimmed,
          ...(aspect ? { aspect } : {}),
          ...(timeRange ? { timeRange } : {}),
        },
        { timeout: 30000 }
      );
      return res.data;
    } catch (err) {
      if (!err.response) {
        console.warn('API /ai/chat offline, using mock response:', err.message);
        await new Promise((r) => setTimeout(r, 600));
        return mockReply();
      }
      throw err;
    }
  },

  async sendChatFeedback({
    question,
    intent,
    helpful,
    reason,
    evidence_source,
    degraded = false,
    fallback_used = false,
  } = {}) {
    const mockFeedback = () => ({
      status: 'success',
      data: {
        ok: true,
        logged: true,
        message: 'Feedback tersimpan.',
      },
    });

    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 250));
      return mockFeedback();
    }

    try {
      const res = await api.post('/ai/chat/feedback', {
        question: String(question || '').trim(),
        intent: String(intent || 'tanya_sentimen'),
        helpful: Boolean(helpful),
        ...(reason && String(reason).trim() ? { reason: String(reason).trim() } : {}),
        ...(evidence_source ? { evidence_source } : {}),
        degraded: Boolean(degraded),
        fallback_used: Boolean(fallback_used),
      });
      return res.data;
    } catch (err) {
      if (!err.response) {
        console.warn('API /ai/chat/feedback offline, using mock response:', err.message);
        return mockFeedback();
      }
      throw err;
    }
  },

  _buildMockAbsa(rawText, minConfidence = null) {
    const text = String(rawText || '').trim();
    const lower = text.toLowerCase();
    const cleanText = lower.replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim();

    const rules = {
      rasa: {
        pos: ['enak', 'gurih', 'mantap', 'sedap', 'lezat', 'empuk', 'nikmat', 'kaldu', 'segar'],
        neg: ['asin', 'hambar', 'keras', 'bau', 'amis', 'dingin', 'kecewa', 'kurang enak'],
      },
      harga: {
        pos: ['murah', 'terjangkau', 'hemat', 'worth', 'sepadan', 'ramah kantong', 'ekonomis'],
        neg: ['mahal', 'kemahalan', 'overprice', 'dikit', 'sedikit'],
      },
      pelayanan: {
        pos: ['ramah', 'cepat', 'sigap', 'sopan', 'cekatan', 'responsif', 'baik'],
        neg: ['lama', 'lambat', 'jutek', 'antre', 'antri', 'kasar', 'cuek'],
      },
      tempat: {
        pos: ['bersih', 'nyaman', 'luas', 'adem', 'rapi', 'parkir luas', 'strategis'],
        neg: ['panas', 'kotor', 'sempit', 'pengap', 'parkir susah', 'sumpek', 'berisik'],
      },
    };

    const aspects = {};
    let posCount = 0;
    let negCount = 0;

    Object.entries(rules).forEach(([aspect, kw]) => {
      const hasPos = kw.pos.some((w) => lower.includes(w));
      const hasNeg = kw.neg.some((w) => lower.includes(w));
      let label = 'not_mentioned';
      let scores = { negative: 0.08, not_mentioned: 0.84, positive: 0.08 };
      let confidence = 0.84;

      if (hasNeg && !hasPos) {
        label = 'negative';
        confidence = 0.83;
        scores = { negative: 0.83, not_mentioned: 0.11, positive: 0.06 };
      } else if (hasPos) {
        label = 'positive';
        confidence = 0.88;
        scores = { negative: 0.05, not_mentioned: 0.07, positive: 0.88 };
      }

      if (
        minConfidence !== null &&
        minConfidence !== undefined &&
        (label === 'positive' || label === 'negative') &&
        confidence < Number(minConfidence)
      ) {
        label = 'uncertain';
      }

      if (label === 'positive') posCount += 1;
      if (label === 'negative') negCount += 1;

      aspects[aspect] = { label, confidence, scores };
    });

    let overall = 'neutral';
    if (posCount > 0 && negCount > 0) overall = 'mixed';
    else if (posCount > 0) overall = 'positive';
    else if (negCount > 0) overall = 'negative';

    return {
      text,
      clean_text: cleanText,
      aspects,
      overall,
    };
  },

  async predictSentiment({ text, min_confidence = null } = {}) {
    const payload = {
      text: String(text || '').trim(),
      ...(min_confidence !== null && min_confidence !== undefined && min_confidence !== ''
        ? { min_confidence: Number(min_confidence) }
        : {}),
    };

    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 350));
      return {
        status: 'success',
        data: this._buildMockAbsa(payload.text, payload.min_confidence ?? null),
      };
    }

    try {
      const res = await api.post('/ai/predict-sentiment', payload, { timeout: 20000 });
      return res.data;
    } catch (err) {
      if (!err.response) {
        console.warn('API /ai/predict-sentiment offline, using mock ABSA fallback:', err.message);
        return {
          status: 'success',
          data: this._buildMockAbsa(payload.text, payload.min_confidence ?? null),
        };
      }
      throw err;
    }
  },

  async predictAspect({ text, min_confidence = null } = {}) {
    const res = await this.predictSentiment({ text, min_confidence });
    if (res?.data) {
      const { overall: _unused, ...aspectOnly } = res.data;
      return { ...res, data: aspectOnly };
    }
    return res;
  },

  async summarizeReviews({ texts = [], min_confidence = null } = {}) {
    const cleaned = Array.isArray(texts)
      ? texts.map((t) => String(t || '').trim()).filter((t) => t.length >= 3)
      : [];

    const buildMockSummary = () => {
      const summary = {
        rasa: { positive: 0, negative: 0, not_mentioned: 0, uncertain: 0, positive_share: null },
        tempat: { positive: 0, negative: 0, not_mentioned: 0, uncertain: 0, positive_share: null },
        harga: { positive: 0, negative: 0, not_mentioned: 0, uncertain: 0, positive_share: null },
        pelayanan: { positive: 0, negative: 0, not_mentioned: 0, uncertain: 0, positive_share: null },
      };

      cleaned.forEach((t) => {
        const pred = this._buildMockAbsa(t, min_confidence);
        Object.entries(pred.aspects).forEach(([asp, info]) => {
          summary[asp][info.label] = (summary[asp][info.label] || 0) + 1;
        });
      });

      Object.values(summary).forEach((s) => {
        const mentioned = s.positive + s.negative;
        s.positive_share = mentioned > 0 ? Number((s.positive / mentioned).toFixed(4)) : null;
      });

      return {
        status: 'success',
        data: {
          total_reviews: cleaned.length,
          aspects: summary,
        },
      };
    };

    if (isMockMode) {
      await new Promise((r) => setTimeout(r, 450));
      return buildMockSummary();
    }

    try {
      const payload = {
        texts: cleaned,
        ...(min_confidence !== null && min_confidence !== undefined && min_confidence !== ''
          ? { min_confidence: Number(min_confidence) }
          : {}),
      };
      const res = await api.post('/ai/summarize', payload, { timeout: 30000 });
      return res.data;
    } catch (err) {
      if (!err.response) {
        console.warn('API /ai/summarize offline, using mock summary fallback:', err.message);
        return buildMockSummary();
      }
      throw err;
    }
  },

  async getAiMetrics() {
    if (isMockMode) {
      return {
        status: 'success',
        data: { enabled: true, counters: {}, latency: {} },
      };
    }
    const res = await api.get('/ai/metrics');
    return res.data;
  },
};

export default api;
