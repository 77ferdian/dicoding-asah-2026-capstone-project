const { ApifyClient } = require('apify-client');
const NotFoundError = require('../../exceptions/NotFoundError');
const ExpansionRepository = require('./ExpansionRepository');
const pool = require('../../utils/dbPool');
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
  placeId: 'ChIJHzk2Xk_71y0RP_-DtaUrqB8',
  name: 'Bakso Lintang (Pusat)',
  address: 'Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya, Jawa Timur 60232',
  lat: -7.3175289,
  lng: 112.722269,
  rating: 4.7,
  reviewCount: 1800,
};

const FALLBACK_COMPETITORS = [
  {
    id: 'ChIJy0Sdzr371y0Rna2cPzA1jbQ',
    placeId: 'ChIJy0Sdzr371y0Rna2cPzA1jbQ',
    name: 'Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris',
    address: 'Jl. Darmokali No.1E, Darmo, Kec. Wonokromo, Surabaya, Jawa Timur 60241',
    lat: -7.2926469,
    lng: 112.7417471,
    rating: 4.6,
    reviewCount: 1950,
  },
  {
    id: 'ChIJl97saQz81y0RLkToSynTwVU',
    placeId: 'ChIJl97saQz81y0RLkToSynTwVU',
    name: 'Bakso Pratama',
    address: 'Jl. Raya Dukuh Kupang Barat No.111A, Dukuh Kupang, Kec. Dukuhpakis, Surabaya, Jawa Timur 60189',
    lat: -7.2842517,
    lng: 112.7082558,
    rating: 4.6,
    reviewCount: 2729,
  },
  {
    id: 'ChIJ8Z0YKhL81y0R8grZSjIIflU',
    placeId: 'ChIJ8Z0YKhL81y0R8grZSjIIflU',
    name: 'Bakso Omen Again',
    address: 'Jl. Raya Darmo Baru Barat No.19-I, Sonokwijenan, Kec. Sukomanunggal, Surabaya, Jawa Timur 60189',
    lat: -7.2843461,
    lng: 112.7005948,
    rating: 4.6,
    reviewCount: 1950,
  },
  {
    id: 'ChIJdStktFj51y0RBYutK2lYa6I',
    placeId: 'ChIJdStktFj51y0RBYutK2lYa6I',
    name: 'Bakso So\'un & Mie Ayam "Mojopahit"',
    address: 'Jl. Anjasmoro No.5b, Sawahan, Kec. Sawahan, Surabaya, Jawa Timur 60251',
    lat: -7.259215,
    lng: 112.7316017,
    rating: 4.6,
    reviewCount: 1950,
  },
  {
    id: 'ChIJ3_Wqt2371y0R4DMeW-VeAGU',
    placeId: 'ChIJ3_Wqt2371y0R4DMeW-VeAGU',
    name: 'Bakso Mas Roy',
    address: 'Jl. Dr. Ir. H. Soekarno, Klampis Ngasem, Kec. Sukolilo, Surabaya, Jawa Timur 60117',
    lat: -7.2922527,
    lng: 112.781058,
    rating: 3.7,
    reviewCount: 3594,
  },
];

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
  const cacheKey = `expansion:geocode:${query.trim().toLowerCase()}`;
  try {
    const cached = await cacheService.get(cacheKey);
    return JSON.parse(cached);
  } catch {
    // Redis miss -> cek PostgreSQL ai_cache
  }

  try {
    const dbCached = await expansionRepository.getPersistentCache(cacheKey);
    if (Array.isArray(dbCached)) {
      await cacheService.set(cacheKey, JSON.stringify(dbCached), 86400);
      return dbCached;
    }
  } catch {
    // DB miss -> panggil Google Places API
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

  await cacheService.set(cacheKey, JSON.stringify(results), 86400);
  try {
    await expansionRepository.setPersistentCache(cacheKey, results, 30 * 86400);
  } catch {
    // Best-effort DB cache
  }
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

  const sortedIds = [...placeIds].map(String).sort().join(',');
  const cacheKey = `expansion:apify:${sortedIds}:${maxReviews}`;

  try {
    const cached = await cacheService.get(cacheKey);
    return JSON.parse(cached);
  } catch {
    // Redis miss -> cek PostgreSQL ai_cache
  }

  try {
    const dbCached = await expansionRepository.getPersistentCache(cacheKey);
    if (Array.isArray(dbCached)) {
      await cacheService.set(cacheKey, JSON.stringify(dbCached), 86400);
      return dbCached;
    }
  } catch {
    // DB miss -> jalankan Apify Actor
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
  const resultItems = items || [];

  await cacheService.set(cacheKey, JSON.stringify(resultItems), 86400);
  try {
    await expansionRepository.setPersistentCache(cacheKey, resultItems, 7 * 86400);
  } catch {
    // Best-effort DB cache
  }

  return resultItems;
}

async function fetchPlaceDetailsById(placeId) {
  const apiKey = process.env.GOOGLE_PLACES_API_KEY;
  if (!apiKey || !placeId) return null;

  const res = await fetch(`https://places.googleapis.com/v1/places/${encodeURIComponent(placeId)}?languageCode=id`, {
    method: 'GET',
    headers: {
      'X-Goog-Api-Key': apiKey,
      'X-Goog-FieldMask': 'id,displayName,formattedAddress,location,rating,userRatingCount',
    },
  });

  if (!res.ok) {
    throw new Error(`Google Places Details error: ${res.status}`);
  }
  const place = await res.json();
  if (!place?.location?.latitude || !place?.location?.longitude) return null;

  return {
    id: 'lb-main',
    placeId: place.id || placeId,
    name: place.displayName?.text ? `${place.displayName.text} (Pusat)` : MAIN_BUSINESS.name,
    address: place.formattedAddress || MAIN_BUSINESS.address,
    lat: place.location.latitude,
    lng: place.location.longitude,
    rating: place.rating || MAIN_BUSINESS.rating,
    reviewCount: place.userRatingCount || MAIN_BUSINESS.reviewCount,
    source: 'google_places_api',
  };
}

async function resolveMainBusiness() {
  let dbPlaceId = MAIN_BUSINESS.placeId;
  let dbFallback = null;

  try {
    const res = await pool.query(
      `SELECT place_id, name, address, lat::float AS lat, lng::float AS lng,
              rating::float AS rating, reviews_count
       FROM staging.businesses
       WHERE is_main = TRUE
       LIMIT 1`
    );
    if (res.rows.length > 0) {
      const row = res.rows[0];
      if (row.place_id) dbPlaceId = row.place_id;
      dbFallback = {
        id: 'lb-main',
        placeId: dbPlaceId,
        name: row.name ? `${row.name} (Pusat)` : MAIN_BUSINESS.name,
        address: row.address || MAIN_BUSINESS.address,
        lat: Number.isFinite(row.lat) ? row.lat : MAIN_BUSINESS.lat,
        lng: Number.isFinite(row.lng) ? row.lng : MAIN_BUSINESS.lng,
        rating: row.rating || MAIN_BUSINESS.rating,
        reviewCount: row.reviews_count || MAIN_BUSINESS.reviewCount,
        source: 'database',
      };
    }
  } catch {
    // Abaikan jika koneksi DB belum siap, lanjut ke Google Places API
  }

  // Prioritaskan koordinat, alamat, rating & jumlah ulasan real-time dari Google Places API
  try {
    const livePlace = await fetchPlaceDetailsById(dbPlaceId);
    if (livePlace) return livePlace;
  } catch (err) {
    console.warn('Google Places Details fallback ke DB/konstanta:', err.message);
  }

  return dbFallback || MAIN_BUSINESS;
}

async function getMapData() {
  const cacheKey = 'expansion:map-data:v3';
  try {
    const cached = await cacheService.get(cacheKey);
    return JSON.parse(cached);
  } catch {
    // Redis miss -> cek PostgreSQL ai_cache
  }

  try {
    const dbCached = await expansionRepository.getPersistentCache(cacheKey);
    if (dbCached?.mainBusiness && Array.isArray(dbCached.competitors)) {
      await cacheService.set(cacheKey, JSON.stringify(dbCached), 21600);
      return dbCached;
    }
  } catch {
    // DB miss -> panggil Google Places API
  }

  const mainBusiness = await resolveMainBusiness();
  const isMainSelf = (c) =>
    c.placeId === mainBusiness.placeId ||
    c.id === mainBusiness.placeId ||
    String(c.name || '').trim().toLowerCase() === 'bakso lintang';

  let competitors = [];
  try {
    const rawNearby = await searchNearbyCompetitors(mainBusiness.lat, mainBusiness.lng, 2500);
    competitors = rawNearby.filter((c) => !isMainSelf(c));
  } catch (err) {
    console.warn('Fallback ke data kompetitor terverifikasi karena Google Places error:', err.message);
    competitors = FALLBACK_COMPETITORS.map((c) => ({
      ...c,
      strengthScore: Math.round(c.reviewCount * c.rating),
      distanceM: haversineDistanceMeters(mainBusiness.lat, mainBusiness.lng, c.lat, c.lng),
    }));
  }

  const payload = {
    mainBusiness,
    existingBranches: [],
    competitors,
  };
  await cacheService.set(cacheKey, JSON.stringify(payload), 21600);
  try {
    await expansionRepository.setPersistentCache(cacheKey, payload, 7 * 86400);
  } catch {
    // Best-effort DB cache
  }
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
  { userId = null, radius = 1000, weights = null, supportingFactors = [], forceRefresh = false } = {}
) {
  const numericId = Number(id);
  const candidate = await findCandidate(numericId, userId);
  if (!candidate) {
    throw new NotFoundError('Kandidat tidak ditemukan.');
  }

  const nearbyCacheKey = `expansion:nearby:${numericId}:${radius}`;
  let nearbyCompetitors = null;
  let savedInsight = null;
  let fromCache = false;

  if (!forceRefresh) {
    try {
      const cachedNearby = await cacheService.get(nearbyCacheKey);
      nearbyCompetitors = JSON.parse(cachedNearby);
      fromCache = true;
    } catch {
      // Redis miss -> cek analytics.expansion_analyses
    }

    try {
      const existing = await expansionRepository.getLatestAnalysis(numericId, radius, 7);
      if (existing) {
        if (!Array.isArray(nearbyCompetitors) && Array.isArray(existing.nearby_competitors)) {
          nearbyCompetitors = existing.nearby_competitors;
          fromCache = true;
          await cacheService.set(nearbyCacheKey, JSON.stringify(nearbyCompetitors), 86400);
        }
        if (existing.ai_recommendation) {
          savedInsight = { ...existing.ai_recommendation, cached: true };
        }
      }
    } catch {
      // DB miss -> lanjut panggil Places API bila nearbyCompetitors belum ada
    }
  }

  if (!Array.isArray(nearbyCompetitors)) {
    nearbyCompetitors = [];
    try {
      nearbyCompetitors = await searchNearbyCompetitors(candidate.lat, candidate.lng, radius);
      await cacheService.set(nearbyCacheKey, JSON.stringify(nearbyCompetitors), 86400);
    } catch (err) {
      console.warn('Nearby search fallback:', err.message);
    }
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
    cached: fromCache,
    savedInsight,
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

async function generateInsight(id, { userId = null, radius = 1000, forceRefresh = false } = {}) {
  const numericId = Number(id);
  const candidate = await findCandidate(numericId, userId);
  if (!candidate) {
    throw new NotFoundError('Kandidat tidak ditemukan.');
  }

  const insightCacheKey = `expansion:insight:${numericId}:${radius}`;

  if (!forceRefresh) {
    try {
      const cached = await cacheService.get(insightCacheKey);
      return { ...JSON.parse(cached), cached: true };
    } catch {
      // Redis miss -> cek PostgreSQL analytics.expansion_analyses
    }

    try {
      const existing = await expansionRepository.getLatestAnalysis(numericId, radius, 7);
      if (existing?.ai_recommendation) {
        const persisted = { ...existing.ai_recommendation, cached: true };
        await cacheService.set(insightCacheKey, JSON.stringify(persisted), 86400);
        return persisted;
      }
    } catch {
      // DB miss -> generate baru via Apify + Gemini
    }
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
          cached: false,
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
      cached: false,
      summary: `Lokasi ${candidate.label} memiliki skor ${analysis.totalScore}/100 (${analysis.label}) dengan ${analysis.nearbyCompetitors.length} kompetitor dalam radius ${radius}m.`,
      opportunities:
        'Aspek pelayanan dan konsistensi rasa Lintang Bakso dapat menjadi pembeda kuat dibanding warung bakso sekitar.',
      risks:
        'Perlu mengantisipasi persaingan harga dan visibilitas papan nama di area dengan kepadatan kuliner tinggi.',
      fieldVerification:
        'Verifikasi arus lalu lintas jam makan siang (12.00–14.00), ketersediaan parkir motor/mobil, serta harga sewa ruko.',
    };
  }

  await cacheService.set(insightCacheKey, JSON.stringify(recommendation), 86400);
  try {
    await expansionRepository.saveAiRecommendation(numericId, recommendation, radius);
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
