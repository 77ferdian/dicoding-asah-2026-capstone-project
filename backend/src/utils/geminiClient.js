const pool = require('./dbPool');

/**
 * Klien REST + RAG Database untuk:
 * 1. Google Gemini API (Auth Key AQ.... dan Standard Key AIza... via x-goog-api-key)
 * 2. 9router / OpenAI-compatible endpoint (sk-... atau LLM_PROVIDER=9router/openai)
 */

const DOMAIN_KEYWORDS = [
  'bakso', 'lintang', 'ulasan', 'review', 'sentimen', 'rasa', 'harga',
  'pelayanan', 'layanan', 'tempat', 'suasana', 'parkir', 'kompetitor',
  'saingan', 'cabang', 'ekspansi', 'lokasi', 'bisnis', 'penjualan',
  'pelanggan', 'strategi', 'saran', 'rekomendasi', 'porsi', 'kuah',
  'menu', 'rating', 'bintang', 'warung', 'umkm', 'makanan', 'minuman',
  'kebersihan', 'antrean', 'kasir', 'pegawai', 'staf', 'outlet',
];

function isInDomainQuestion(question) {
  const lower = String(question || '').toLowerCase();
  return DOMAIN_KEYWORDS.some((kw) => lower.includes(kw));
}

function detectAspectFromText(question, explicitAspect = null) {
  if (explicitAspect) return explicitAspect;
  const lower = String(question || '').toLowerCase();
  if (/(rasa|kuah|pentol|enak|gurih|asin|daging|mie)/.test(lower)) return 'rasa';
  if (/(harga|mahal|murah|porsi|worth|terjangkau)/.test(lower)) return 'harga';
  if (/(pelayanan|layanan|ramah|kasir|cepat|lama|antre|pelayan|staf)/.test(lower)) return 'pelayanan';
  if (/(tempat|suasana|parkir|bersih|nyaman|panas|meja|kursi|lokasi)/.test(lower)) return 'tempat';
  return null;
}

async function fetchDatabaseContext({ question, aspect = null }) {
  const detectedAspect = detectAspectFromText(question, aspect);
  const mentionsCompetitor = /(kompetitor|saingan|banding|pesaing|mas roy|pratama|omen|mojopahit|pak tris)/i.test(
    question
  );

  try {
    // 1. Statistik bisnis dari analytics.mv_business_summary
    const bizRes = await pool.query(
      `SELECT business_title, is_main, rating::float AS rating,
              total_reviews, reviews_with_text, reviews_with_absa,
              average_stars::float AS average_stars,
              positive_star_percentage::float AS positive_star_percentage
       FROM analytics.mv_business_summary
       ORDER BY is_main DESC, total_reviews DESC`
    );

    // 2. Ringkasan 4 aspek Bakso Lintang dari analytics.v_aspect_summary
    const aspectRes = await pool.query(
      `SELECT aspect, total_reviews, mentioned_reviews, positive_reviews,
              negative_reviews, unclassified_reviews
       FROM analytics.v_aspect_summary
       ORDER BY mentioned_reviews DESC`
    );

    // 3. Ambil 8 sampel ulasan nyata terbaru yang relevan
    let reviewRows = [];
    if (mentionsCompetitor) {
      const compRevRes = await pool.query(
        `SELECT b.name AS usaha, r.clean_text AS ulasan, r.stars,
                CASE WHEN r.stars >= 4 THEN 'positive' ELSE 'negative' END AS sentimen,
                ARRAY[]::text[] AS aspek
         FROM staging.reviews_cleaned r
         JOIN staging.businesses b ON b.id = r.business_id
         WHERE r.has_text = TRUE
         ORDER BY b.is_main DESC, r.review_date DESC NULLS LAST
         LIMIT 8`
      );
      reviewRows = compRevRes.rows;
    } else if (detectedAspect) {
      const aspRevRes = await pool.query(
        `SELECT b.name AS usaha, r.clean_text AS ulasan, r.stars,
                COALESCE(asp.sentiment, CASE WHEN r.stars >= 4 THEN 'positive' ELSE 'negative' END) AS sentimen,
                ARRAY[asp.aspect] AS aspek
         FROM staging.reviews_cleaned r
         JOIN staging.businesses b ON b.id = r.business_id AND b.is_main = TRUE
         JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
         JOIN analytics.review_aspect_sentiments asp ON asp.absa_run_id = ar.id AND asp.aspect = $1
         WHERE r.has_text = TRUE AND asp.is_mentioned = TRUE
         ORDER BY r.review_date DESC NULLS LAST
         LIMIT 8`,
        [detectedAspect]
      );
      reviewRows = aspRevRes.rows;
    } else {
      const mainRevRes = await pool.query(
        `SELECT b.name AS usaha, r.clean_text AS ulasan, r.stars,
                CASE WHEN r.stars >= 4 THEN 'positive' ELSE 'negative' END AS sentimen,
                COALESCE(
                  ARRAY_AGG(asp.aspect) FILTER (WHERE asp.is_mentioned = TRUE),
                  ARRAY[]::text[]
                ) AS aspek
         FROM staging.reviews_cleaned r
         JOIN staging.businesses b ON b.id = r.business_id AND b.is_main = TRUE
         LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
         LEFT JOIN analytics.review_aspect_sentiments asp ON asp.absa_run_id = ar.id
         WHERE r.has_text = TRUE
         GROUP BY b.name, r.id, r.clean_text, r.stars, r.review_date
         ORDER BY r.review_date DESC NULLS LAST
         LIMIT 8`
      );
      reviewRows = mainRevRes.rows;
    }

    return {
      hasData: bizRes.rows.length > 0,
      detectedAspect,
      mentionsCompetitor,
      businesses: bizRes.rows,
      aspects: aspectRes.rows,
      evidence: reviewRows.map((r) => ({
        usaha: r.usaha || 'Bakso Lintang',
        ulasan: r.ulasan,
        sentimen: r.sentimen,
        aspek: Array.isArray(r.aspek) ? r.aspek.filter(Boolean) : [],
      })),
    };
  } catch {
    return {
      hasData: false,
      detectedAspect,
      mentionsCompetitor,
      businesses: [],
      aspects: [],
      evidence: [],
    };
  }
}

async function generateTextWithGemini(
  prompt,
  {
    provider = process.env.LLM_PROVIDER || '',
    apiKey = process.env.LLM_API_KEY || process.env.GEMINI_API_KEY,
    baseUrl = process.env.LLM_BASE_URL || 'http://localhost:20128/v1',
    model = process.env.GEMINI_MODEL || process.env.LLM_MODEL || 'gemini-3.5-flash-lite',
  } = {}
) {
  const cleanKey = String(apiKey || '').trim();
  if (!cleanKey) {
    const err = new Error('GEMINI_API_KEY / LLM_API_KEY belum dikonfigurasi.');
    err.statusCode = 503;
    throw err;
  }

  const normalizedProvider = String(provider || '').trim().toLowerCase();
  const isOpenAiCompat =
    normalizedProvider === '9router' ||
    normalizedProvider === 'openai' ||
    cleanKey.startsWith('sk-');

  if (isOpenAiCompat) {
    const endpoint = `${String(baseUrl || 'http://localhost:20128/v1').replace(/\/+$/, '')}/chat/completions`;
    let res;
    try {
      res = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${cleanKey}`,
        },
        body: JSON.stringify({
          model,
          messages: [{ role: 'user', content: prompt }],
        }),
        signal: AbortSignal.timeout(25000),
      });
    } catch {
      const err = new Error(
        `Gagal menghubungi 9router. Pastikan 9router sedang berjalan di ${baseUrl}.`
      );
      err.statusCode = 503;
      throw err;
    }

    if (res.status === 429) {
      const err = new Error('Kuota AI pada 9router sedang penuh. Coba lagi beberapa saat.');
      err.statusCode = 429;
      throw err;
    }

    let data = {};
    try {
      data = await res.json();
    } catch {
      data = {};
    }

    if (!res.ok) {
      const reason = data?.error?.message || `HTTP ${res.status}`;
      const err = new Error(`9router menolak permintaan (${res.status}): ${reason}`);
      err.statusCode = 503;
      throw err;
    }

    const text = data?.choices?.[0]?.message?.content;
    if (!text || !String(text).trim()) {
      const err = new Error('9router mengembalikan respons kosong.');
      err.statusCode = 503;
      throw err;
    }
    return String(text).trim();
  }

  // Gemini API (Auth Key AQ.... & Standard Key AIza... via header x-goog-api-key)
  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;

  let res;
  try {
    res = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-goog-api-key': cleanKey,
      },
      body: JSON.stringify({
        contents: [{ role: 'user', parts: [{ text: prompt }] }],
      }),
      signal: AbortSignal.timeout(25000),
    });
  } catch {
    const err = new Error('Gagal menghubungi layanan Google AI. Periksa koneksi internet.');
    err.statusCode = 503;
    throw err;
  }

  if (res.status === 429) {
    const err = new Error('Kuota Google AI sedang penuh. Coba lagi beberapa saat.');
    err.statusCode = 429;
    throw err;
  }

  let data = {};
  try {
    data = await res.json();
  } catch {
    data = {};
  }

  if (!res.ok) {
    const reason = data?.error?.message || `HTTP ${res.status}`;
    const err = new Error(`Layanan Google AI menolak permintaan (${res.status}): ${reason}`);
    err.statusCode = 503;
    throw err;
  }

  const text = data?.candidates?.[0]?.content?.parts?.[0]?.text;
  if (!text || !String(text).trim()) {
    const err = new Error('Google AI mengembalikan respons kosong.');
    err.statusCode = 503;
    throw err;
  }
  return String(text).trim();
}

async function generateChatFallback({ question, aspect = null, timeRange = 'all' }) {
  if (!isInDomainQuestion(question)) {
    return {
      intent: 'di_luar_konteks',
      answer:
        'Maaf, saya hanya bisa membantu pertanyaan seputar Lintang Bakso dan ulasan pelanggannya (rasa, harga, pelayanan, tempat, sentimen, saran bisnis, atau perbandingan dengan kompetitor).',
      executiveSummary: '',
      actionableRecommendations: [],
      evidence: [],
      cached: false,
    };
  }

  const dbCtx = await fetchDatabaseContext({ question, aspect });

  const bizSummaryText = dbCtx.businesses
    .map(
      (b) =>
        `- ${b.business_title} (${b.is_main ? 'Bisnis Utama' : 'Kompetitor'}): ${b.total_reviews} ulasan, rata-rata bintang ${b.average_stars}, ${b.positive_star_percentage}% rating ≥4`
    )
    .join('\n');

  const aspectSummaryText = dbCtx.aspects
    .map(
      (a) =>
        `- Aspek ${a.aspect}: ${a.mentioned_reviews} dibahas (${a.positive_reviews} positif, ${a.negative_reviews} negatif, ${a.unclassified_reviews} belum terklasifikasi)`
    )
    .join('\n');

  const evidenceText = dbCtx.evidence
    .map((ev, idx) => `${idx + 1}. [${ev.usaha}][${ev.sentimen}]: "${ev.ulasan}"`)
    .join('\n');

  const prompt = `
Kamu adalah Asisten Analis Bisnis AI untuk UMKM kuliner "Bakso Lintang / Lintang Bakso" di Surabaya.
Jawab pertanyaan pengguna BERDASARKAN DATA NYATA DARI DATABASE POSTGRESQL berikut (jangan mengarang angka):

=== STATISTIK BISNIS (analytics.mv_business_summary) ===
${bizSummaryText || 'Belum ada data di database.'}

=== RINGKASAN SENTIMEN 4 ASPEK BAKSO LINTANG (analytics.v_aspect_summary) ===
${aspectSummaryText || 'Belum ada data aspek.'}

=== SAMPEL ULASAN PELANGGAN NYATA (staging.reviews_cleaned) ===
${evidenceText || 'Tidak ada sampel ulasan.'}

Pertanyaan pengguna: ${question}
Filter aspek: ${dbCtx.detectedAspect || aspect || 'semua aspek'}
Rentang waktu: ${timeRange}

Balas HANYA dalam JSON murni tanpa markdown:
{
  "intent": "tanya_sentimen | minta_saran_bisnis | analisis_kompetitor | di_luar_konteks",
  "answer": "Jawaban faktual dan ringkas dalam Bahasa Indonesia (2-4 kalimat) dengan menyebut angka nyata dari database",
  "executiveSummary": "Ringkasan eksekutif singkat 1-2 kalimat",
  "actionableRecommendations": [
    "Langkah konkret 1",
    "Langkah konkret 2"
  ]
}
  `.trim();

  const rawText = await generateTextWithGemini(prompt);
  const jsonMatch = rawText.match(/\{[\s\S]*\}/);
  let parsed = null;
  if (jsonMatch) {
    try {
      parsed = JSON.parse(jsonMatch[0]);
    } catch {
      parsed = null;
    }
  }

  const statistik = dbCtx.hasData
    ? {
        businesses: dbCtx.businesses,
        aspects: dbCtx.aspects,
      }
    : null;

  if (!parsed) {
    return {
      intent: dbCtx.mentionsCompetitor ? 'analisis_kompetitor' : 'tanya_sentimen',
      answer: rawText,
      executiveSummary: rawText,
      actionableRecommendations: [],
      evidence: dbCtx.evidence,
      statistik,
      cached: false,
    };
  }

  const allowedIntents = [
    'tanya_sentimen',
    'minta_saran_bisnis',
    'analisis_kompetitor',
    'di_luar_konteks',
  ];
  const intent = allowedIntents.includes(parsed.intent)
    ? parsed.intent
    : dbCtx.mentionsCompetitor
      ? 'analisis_kompetitor'
      : 'tanya_sentimen';

  return {
    intent,
    answer: parsed.answer || parsed.executiveSummary || rawText,
    executiveSummary: parsed.executiveSummary || parsed.answer || '',
    actionableRecommendations: Array.isArray(parsed.actionableRecommendations)
      ? parsed.actionableRecommendations
      : [],
    evidence: dbCtx.evidence,
    statistik,
    cached: false,
  };
}

module.exports = {
  isInDomainQuestion,
  generateTextWithGemini,
  generateChatFallback,
  fetchDatabaseContext,
};
