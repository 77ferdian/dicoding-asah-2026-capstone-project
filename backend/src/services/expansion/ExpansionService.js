const { ApifyClient } = require('apify-client');
const NotFoundError = require('../../exceptions/NotFoundError');
const ExpansionRepository = require('./ExpansionRepository');
const { cacheService } = require('../cache/CacheService');
const { generateTextWithGemini } = require('../../utils/geminiClient');

const expansionRepository = new ExpansionRepository();

const APIFY_ACTOR_ID = 'Xb8osYTtOjlsgI6k9';

const DEFAULT_WEIGHTS = {
  demand: 0.30,
  competitorPressure: 0.20,
  accessibility: 0.20,
  demographicMatch: 0.15,
  marketGap: 0.15,
};

const MAIN_BUSINESS = {
  id: 'lb-main',
  name: 'Lintang Bakso (Pusat)',
  lat: -7.2575,
  lng: 112.7521,
  rating: 4.5,
  reviewCount: 312,
};

let candidatesStore = [
  { id: 1, label: 'Jl. Gubeng Raya No. 10', lat: -7.265, lng: 112.751, addedAt: '2026-11-24T10:00:00Z' },
  { id: 2, label: 'Jl. Raya Darmo No. 45', lat: -7.27, lng: 112.734, addedAt: '2026-11-24T11:00:00Z' },
];
let nextCandidateId = 3;

function haversineDistanceMeters(lat1, lng1, lat2, lng2) {
  const R = 6371000;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

function normalizeWeights(customWeights) {
  const merged = { ...DEFAULT_WEIGHTS };
  if (customWeights && typeof customWeights === 'object') {
    for (const key of Object.keys(DEFAULT_WEIGHTS)) {
      const val = Number(customWeights[key]);
      if (Number.isFinite(val) && val > 0) {
        merged[key] = val;
      }
    }
  }
  const sum = Object.values(merged).reduce((acc, v) => acc + v, 0) || 1;
  return Object.fromEntries(
    Object.entries(merged).map(([k, v]) => [k, Number((v / sum).toFixed(4))])
  );
}

async function geocodeAddress(query) {
  const cacheKey = `expansion:geocode:${query.toLowerCase()}`;
  try {
    const cached = await cacheService.get(cacheKey);
    return JSON.parse(cached);
  } catch {
    // Cache miss -> panggil Google Places API
  }

  const apiKey = process.env.GOOGLE_PLACES_API_KEY;
  if (!apiKey) {
    throw new Error('GOOGLE_PLACES_API_KEY belum dikonfigurasi.');
  }

  const res = await fetch('https://places.googleapis.com/v1/places:searchText', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Goog-Api-Key': apiKey,
      'X-Goog-FieldMask': 'places.id,places.displayName,places.formattedAddress,places.location',
    },
    body: JSON.stringify({
      textQuery: query,
      languageCode: 'id',
      regionCode: 'ID',
      maxResultCount: 5,
    }),
  });

  if (!res.ok) {
    throw new Error(`Google Places API (New) error: ${res.status}`);
  }
  const data = await res.json();

  const results = (data.places || []).map((place) => ({
    label: place.formattedAddress || place.displayName?.text,
    name: place.displayName?.text,
    placeId: place.id,
    lat: place.location?.latitude,
    lng: place.location?.longitude,
  }));

  await cacheService.set(cacheKey, JSON.stringify(results), 1800);
  return results;
}

async function searchNearbyCompetitors(lat, lng, radius = 1500) {
  const apiKey = process.env.GOOGLE_PLACES_API_KEY;
  if (!apiKey) {
    throw new Error('GOOGLE_PLACES_API_KEY belum dikonfigurasi.');
  }

  const res = await fetch('https://places.googleapis.com/v1/places:searchText', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Goog-Api-Key': apiKey,
      'X-Goog-FieldMask': 'places.id,places.displayName,places.formattedAddress,places.location,places.rating,places.userRatingCount',
    },
    body: JSON.stringify({
      textQuery: 'bakso',
      languageCode: 'id',
      maxResultCount: 15,
      locationBias: {
        circle: {
          center: { latitude: Number(lat), longitude: Number(lng) },
          radius: Number(radius),
        },
      },
    }),
  });

  if (!res.ok) {
    throw new Error(`Google Places Nearby (New) error: ${res.status}`);
  }
  const data = await res.json();

  return (data.places || []).map((place) => {
    const pLat = place.location?.latitude;
    const pLng = place.location?.longitude;
    const rating = place.rating || 0;
    const reviewCount = place.userRatingCount || 0;
    return {
      id: place.id,
      placeId: place.id,
      name: place.displayName?.text,
      address: place.formattedAddress,
      lat: pLat,
      lng: pLng,
      rating,
      reviewCount,
      strengthScore: Math.round(reviewCount * rating),
      distanceM: haversineDistanceMeters(lat, lng, pLat, pLng),
    };
  });
}

async function scrapePlaceReviews(placeIds, maxReviews = 50) {
  const token = process.env.APIFY_API_TOKEN;
  if (!token) {
    throw new Error('APIFY_API_TOKEN belum dikonfigurasi.');
  }
  if (!placeIds || !placeIds.length) {
    return [];
  }

  const client = new ApifyClient({ token });
  const input = {
    placeIds,
    maxReviews,
    reviewsSort: 'newest',
    reviewsFilterString: '',
    language: 'id',
    reviewsOrigin: 'all',
    personalData: true,
  };

  const run = await client.actor(APIFY_ACTOR_ID).call(input);
  const { items } = await client.dataset(run.defaultDatasetId).listItems();
  return items || [];
}

async function getMapData() {
  const cacheKey = 'expansion:map-data';
  try {
    const cached = await cacheService.get(cacheKey);
    return JSON.parse(cached);
  } catch {
    // Cache miss -> query Places API
  }

  let competitors = [];
  try {
    competitors = await searchNearbyCompetitors(MAIN_BUSINESS.lat, MAIN_BUSINESS.lng, 2000);
  } catch (err) {
    console.warn('Fallback ke mock kompetitor karena Google Places error:', err.message);
    competitors = [
      { id: 'c1', name: 'Bakso Malang Cak Eko', lat: -7.262, lng: 112.748, rating: 4.1, reviewCount: 189, strengthScore: Math.round(189 * 4.1), distanceM: 620 },
      { id: 'c2', name: 'Bakso Solo Pak Budi', lat: -7.253, lng: 112.757, rating: 4.3, reviewCount: 274, strengthScore: Math.round(274 * 4.3), distanceM: 480 },
      { id: 'c3', name: 'Warung Bakso Pak Jarwo', lat: -7.26, lng: 112.756, rating: 3.7, reviewCount: 95, strengthScore: Math.round(95 * 3.7), distanceM: 740 },
    ];
  }

  const payload = {
    mainBusiness: MAIN_BUSINESS,
    existingBranches: [],
    competitors,
  };
  await cacheService.set(cacheKey, JSON.stringify(payload), 1800);
  return payload;
}

async function listCandidates(userId = null) {
  try {
    const rows = await expansionRepository.listCandidates(userId);
    return rows;
  } catch {
    return [...candidatesStore];
  }
}

async function addCandidate({ userId = null, label, lat, lng, placeId = null }) {
  await cacheService.delete('expansion:map-data');
  try {
    return await expansionRepository.addCandidate({ userId, label, lat, lng, placeId });
  } catch {
    const newCandidate = {
      id: nextCandidateId++,
      label,
      lat: Number(lat),
      lng: Number(lng),
      addedAt: new Date().toISOString(),
    };
    candidatesStore.push(newCandidate);
    return newCandidate;
  }
}

async function findCandidate(id, userId = null) {
  const numericId = Number(id);
  try {
    return await expansionRepository.getCandidateById(numericId, userId);
  } catch {
    return candidatesStore.find((c) => c.id === numericId) || null;
  }
}

async function deleteCandidate(id, userId = null) {
  const numericId = Number(id);
  await cacheService.delete('expansion:map-data');
  try {
    const deleted = await expansionRepository.deleteCandidate(numericId, userId);
    if (!deleted) {
      throw new NotFoundError('Kandidat tidak ditemukan.');
    }
  } catch (err) {
    if (err instanceof NotFoundError) throw err;
    const exists = candidatesStore.some((c) => c.id === numericId);
    if (!exists) {
      throw new NotFoundError('Kandidat tidak ditemukan.');
    }
    candidatesStore = candidatesStore.filter((c) => c.id !== numericId);
  }
}

async function analyzeCandidate(
  id,
  { userId = null, radius = 1000, weights = null, supportingFactors = [] } = {}
) {
  const numericId = Number(id);
  const candidate = await findCandidate(numericId, userId);
  if (!candidate) {
    throw new NotFoundError('Kandidat tidak ditemukan.');
  }

  let nearbyCompetitors = [];
  try {
    nearbyCompetitors = await searchNearbyCompetitors(candidate.lat, candidate.lng, radius);
  } catch (err) {
    console.warn('Nearby search fallback:', err.message);
  }

  nearbyCompetitors = nearbyCompetitors
    .map((c) => ({
      ...c,
      strengthScore: c.strengthScore ?? Math.round((c.reviewCount || 0) * (c.rating || 0)),
    }))
    .sort((a, b) => b.strengthScore - a.strengthScore || a.distanceM - b.distanceM);

  const strongestCompetitor = nearbyCompetitors[0] || null;
  const competitorCount = nearbyCompetitors.length;
  const avgCompRating =
    competitorCount > 0
      ? nearbyCompetitors.reduce((sum, c) => sum + (c.rating || 0), 0) / competitorCount
      : 3.8;

  const competitorPressure = Math.max(20, Math.min(95, Math.round(100 - competitorCount * 8)));
  const demand = Math.max(40, Math.min(95, Math.round(65 + Math.min(competitorCount, 5) * 4)));
  const accessibility = 78;
  const demographicMatch = 75;
  const marketGap = Math.max(30, Math.min(95, Math.round((5 - avgCompRating) * 25 + 45)));

  const normalizedWeights = normalizeWeights(weights);
  const supportingBonus = Array.isArray(supportingFactors) ? supportingFactors.length : 0;

  const baseScore = Math.round(
    demand * normalizedWeights.demand +
      competitorPressure * normalizedWeights.competitorPressure +
      accessibility * normalizedWeights.accessibility +
      demographicMatch * normalizedWeights.demographicMatch +
      marketGap * normalizedWeights.marketGap
  );
  const totalScore = Math.min(100, baseScore + supportingBonus);

  let label = 'Kurang Disarankan';
  if (totalScore >= 75) label = 'Sangat Potensial';
  else if (totalScore >= 60) label = 'Potensial';
  else if (totalScore >= 40) label = 'Perlu Pertimbangan';

  const result = {
    candidateId: numericId,
    radius,
    totalScore,
    supportingBonus,
    label,
    strongestCompetitor,
    breakdown: [
      { key: 'demand', label: 'Potensi permintaan', score: demand, weight: normalizedWeights.demand },
      { key: 'competitorPressure', label: 'Tekanan kompetitor', score: competitorPressure, weight: normalizedWeights.competitorPressure },
      { key: 'accessibility', label: 'Aksesibilitas lokasi', score: accessibility, weight: normalizedWeights.accessibility },
      { key: 'demographicMatch', label: 'Kecocokan demografi', score: demographicMatch, weight: normalizedWeights.demographicMatch },
      { key: 'marketGap', label: 'Celah pasar', score: marketGap, weight: normalizedWeights.marketGap },
    ],
    aspectGap: [
      { aspect: 'rasa', label: 'Rasa', ours: 0.82, competitors: 0.61 },
      { aspect: 'harga', label: 'Harga', ours: 0.74, competitors: 0.78 },
      { aspect: 'pelayanan', label: 'Pelayanan', ours: 0.78, competitors: 0.52 },
      { aspect: 'tempat', label: 'Tempat', ours: 0.65, competitors: 0.7 },
    ],
    nearbyCompetitors,
  };

  try {
    await expansionRepository.saveAnalysis(numericId, result);
  } catch {
    // Best-effort DB save
  }

  return result;
}

async function compareCandidates(ids, { userId = null, radius = 1000, weights = null } = {}) {
  const results = [];
  for (const id of ids) {
    const numericId = Number(id);
    const candidate = await findCandidate(numericId, userId);
    if (candidate) {
      const analysis = await analyzeCandidate(numericId, { userId, radius, weights });
      results.push({ candidate, analysis });
    }
  }
  return results;
}

async function generateInsight(id, { userId = null, radius = 1000 } = {}) {
  const numericId = Number(id);
  const candidate = await findCandidate(numericId, userId);
  if (!candidate) {
    throw new NotFoundError('Kandidat tidak ditemukan.');
  }

  const analysis = await analyzeCandidate(numericId, { userId, radius });

  let scrapedReviewsText = '';
  const topPlaceIds = analysis.nearbyCompetitors
    .map((c) => c.placeId)
    .filter(Boolean)
    .slice(0, 2);

  if (topPlaceIds.length > 0 && process.env.APIFY_API_TOKEN) {
    try {
      const items = await scrapePlaceReviews(topPlaceIds, 10);
      scrapedReviewsText = items
        .slice(0, 10)
        .map((r) => `[${r.title || 'Kompetitor'}][Rating ${r.stars || '-'}]: ${r.text || ''}`)
        .filter((line) => line.trim().length > 0)
        .join('\n');
    } catch (err) {
      console.warn('Apify scraping skipped:', err.message);
    }
  }

  let recommendation = null;
  if (
    (process.env.LLM_API_KEY || process.env.GEMINI_API_KEY) &&
    process.env.GEMINI_API_KEY !== 'AIzaSy...'
  ) {
    try {
      const prompt = `
Kamu adalah konsultan ekspansi bisnis kuliner UMKM di Indonesia.
Analisis kandidat lokasi cabang baru Lintang Bakso:
Lokasi: ${candidate.label} (${candidate.lat}, ${candidate.lng})
Radius analisis: ${radius} meter
Skor total: ${analysis.totalScore}/100 (${analysis.label})
Jumlah kompetitor sekitar: ${analysis.nearbyCompetitors.length}
Kompetitor terkuat: ${analysis.strongestCompetitor ? `${analysis.strongestCompetitor.name} (skor kekuatan ${analysis.strongestCompetitor.strengthScore})` : 'Tidak ada'}

Contoh ulasan kompetitor sekitar:
${scrapedReviewsText || 'Tidak ada data ulasan tambahan.'}

Berikan insight dalam format JSON murni tanpa markdown:
{
  "summary": "Ringkasan potensi lokasi 2 kalimat",
  "opportunities": "Peluang utama di lokasi ini",
  "risks": "Risiko yang perlu diantisipasi",
  "fieldVerification": "Hal yang wajib dicek saat survei lapangan"
}
      `.trim();

      const text = await generateTextWithGemini(prompt);
      const match = text.match(/\{[\s\S]*\}/);
      if (match) {
        recommendation = {
          candidateId: numericId,
          fallback: false,
          ...JSON.parse(match[0]),
        };
      }
    } catch (err) {
      console.warn('Gemini insight fallback:', err.message);
    }
  }

  if (!recommendation) {
    recommendation = {
      candidateId: numericId,
      fallback: true,
      summary: `Lokasi ${candidate.label} memiliki skor ${analysis.totalScore}/100 (${analysis.label}) dengan ${analysis.nearbyCompetitors.length} kompetitor dalam radius ${radius}m.`,
      opportunities:
        'Aspek pelayanan dan konsistensi rasa Lintang Bakso dapat menjadi pembeda kuat dibanding warung bakso sekitar.',
      risks:
        'Perlu mengantisipasi persaingan harga dan visibilitas papan nama di area dengan kepadatan kuliner tinggi.',
      fieldVerification:
        'Verifikasi arus lalu lintas jam makan siang (12.00–14.00), ketersediaan parkir motor/mobil, serta harga sewa ruko.',
    };
  }

  try {
    await expansionRepository.saveAiRecommendation(numericId, recommendation);
  } catch {
    // Best-effort DB save
  }

  return recommendation;
}

module.exports = {
  geocodeAddress,
  searchNearbyCompetitors,
  scrapePlaceReviews,
  getMapData,
  listCandidates,
  addCandidate,
  deleteCandidate,
  analyzeCandidate,
  compareCandidates,
  generateInsight,
};
