/**
 * expansionApi.js
 * Semua pemanggilan endpoint fitur Ekspansi Cabang.
 * Menggunakan instance axios yang sudah ada di utils/api.js.
 * Jika mode mock aktif atau backend offline (!err.response), otomatis jatuh ke mock data.
 * Error HTTP 401/403/429/5xx dari backend tetap diteruskan agar UI dapat menanganinya sesuai PRD.
 */
import api from '../../../utils/api';

const isMockMode =
  import.meta.env.VITE_USE_MOCK === 'true' ||
  import.meta.env.VITE_USE_MOCK === undefined;

export const DEFAULT_WEIGHTS = {
  demand: 0.30,
  competitorPressure: 0.20,
  accessibility: 0.20,
  demographicMatch: 0.15,
  marketGap: 0.15,
};

// ─── Helper Geometri ─────────────────────────────────────────────────────────

function haversineMeters(lat1, lng1, lat2, lng2) {
  const R = 6371000;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

// ─── Mock Data ───────────────────────────────────────────────────────────────

const MOCK_MAP_DATA = {
  mainBusiness: {
    id: 'lb-main',
    placeId: 'ChIJHzk2Xk_71y0RP_-DtaUrqB8',
    name: 'Bakso Lintang (Pusat)',
    address: 'Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya, Jawa Timur 60232',
    lat: -7.3175289,
    lng: 112.722269,
    rating: 4.7,
    reviewCount: 1800,
    aspectScores: { rasa: 4.7, harga: 4.5, pelayanan: 4.4, tempat: 4.3 },
  },
  existingBranches: [],
  competitors: [
    {
      id: 'ChIJy0Sdzr371y0Rna2cPzA1jbQ',
      name: 'Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris',
      address: 'Jl. Darmokali No.1E, Darmo, Kec. Wonokromo, Surabaya',
      lat: -7.2926469,
      lng: 112.7417471,
      rating: 4.6,
      reviewCount: 1950,
      distanceM: haversineMeters(-7.3175289, 112.722269, -7.2926469, 112.7417471),
      aspectScores: { rasa: 4.6, harga: 4.5, pelayanan: 4.4, tempat: 4.3 },
    },
    {
      id: 'ChIJl97saQz81y0RLkToSynTwVU',
      name: 'Bakso Pratama',
      address: 'Jl. Raya Dukuh Kupang Barat No.111A, Kec. Dukuhpakis, Surabaya',
      lat: -7.2842517,
      lng: 112.7082558,
      rating: 4.6,
      reviewCount: 2729,
      distanceM: haversineMeters(-7.3175289, 112.722269, -7.2842517, 112.7082558),
      aspectScores: { rasa: 4.6, harga: 4.4, pelayanan: 4.3, tempat: 4.4 },
    },
    {
      id: 'ChIJ8Z0YKhL81y0R8grZSjIIflU',
      name: 'Bakso Omen Again',
      address: 'Jl. Raya Darmo Baru Barat No.19-I, Kec. Sukomanunggal, Surabaya',
      lat: -7.2843461,
      lng: 112.7005948,
      rating: 4.6,
      reviewCount: 1950,
      distanceM: haversineMeters(-7.3175289, 112.722269, -7.2843461, 112.7005948),
      aspectScores: { rasa: 4.6, harga: 4.5, pelayanan: 4.3, tempat: 4.2 },
    },
    {
      id: 'ChIJdStktFj51y0RBYutK2lYa6I',
      name: 'Bakso So\'un & Mie Ayam "Mojopahit"',
      address: 'Jl. Anjasmoro No.5b, Sawahan, Kec. Sawahan, Surabaya',
      lat: -7.259215,
      lng: 112.7316017,
      rating: 4.6,
      reviewCount: 1950,
      distanceM: haversineMeters(-7.3175289, 112.722269, -7.259215, 112.7316017),
      aspectScores: { rasa: 4.7, harga: 4.4, pelayanan: 4.4, tempat: 4.5 },
    },
    {
      id: 'ChIJ3_Wqt2371y0R4DMeW-VeAGU',
      name: 'Bakso Mas Roy',
      address: 'Jl. Dr. Ir. H. Soekarno, Klampis Ngasem, Kec. Sukolilo, Surabaya',
      lat: -7.2922527,
      lng: 112.781058,
      rating: 3.7,
      reviewCount: 3594,
      distanceM: haversineMeters(-7.3175289, 112.722269, -7.2922527, 112.781058),
      aspectScores: { rasa: 3.9, harga: 3.8, pelayanan: 3.4, tempat: 3.7 },
    },
  ],
};

const MOCK_CANDIDATES = [
  { id: 1, label: 'Jl. Gubeng Raya No. 10', lat: -7.2650, lng: 112.7510, addedAt: '2026-11-24T10:00:00Z' },
  { id: 2, label: 'Jl. Raya Darmo No. 45', lat: -7.2700, lng: 112.7340, addedAt: '2026-11-24T11:00:00Z' },
];

const MOCK_SURABAYA_PLACES = [
  { label: 'Jl. Gubeng Raya, Gubeng, Surabaya', lat: -7.2654, lng: 112.7514 },
  { label: 'Jl. Raya Darmo, Wonokromo, Surabaya', lat: -7.2706, lng: 112.7345 },
  { label: 'Jl. Basuki Rahmat, Genteng, Surabaya', lat: -7.2634, lng: 112.7422 },
  { label: 'Jl. Tunjungan, Genteng, Surabaya', lat: -7.2591, lng: 112.7385 },
  { label: 'Jl. Raya Rungkut Industri, Rungkut, Surabaya', lat: -7.3264, lng: 112.7652 },
  { label: 'Jl. Raya Mulyosari, Mulyorejo, Surabaya', lat: -7.2662, lng: 112.7945 },
  { label: 'Jl. Ahmad Yani, Gayungan, Surabaya', lat: -7.3210, lng: 112.7289 },
  { label: 'Jl. Mayjen Sungkono, Dukuh Pakis, Surabaya', lat: -7.2896, lng: 112.7098 },
  { label: 'Jl. Kenjeran, Tambaksari, Surabaya', lat: -7.2430, lng: 112.7712 },
  { label: 'Jl. Diponegoro, Tegalsari, Surabaya', lat: -7.2815, lng: 112.7324 },
];

let mockCandidates = [...MOCK_CANDIDATES];
let nextId = 3;

function clamp(val, min = 10, max = 98) {
  return Math.max(min, Math.min(max, Math.round(val)));
}

function getScoreLabelText(score) {
  if (score >= 75) return 'Sangat Potensial';
  if (score >= 60) return 'Potensial';
  if (score >= 40) return 'Perlu Pertimbangan';
  return 'Kurang Disarankan';
}

function mockAnalysis(candidateId, radius = 1000, customWeights = null) {
  const candidate = mockCandidates.find((c) => String(c.id) === String(candidateId)) ?? {
    id: candidateId,
    lat: -7.262,
    lng: 112.748,
  };

  // Hitung jarak nyata dari kandidat ke setiap kompetitor
  const competitorsWithDist = MOCK_MAP_DATA.competitors.map((c) => ({
    ...c,
    distanceM: haversineMeters(candidate.lat, candidate.lng, c.lat, c.lng),
  }));

  const nearbyCompetitors = competitorsWithDist
    .filter((c) => c.distanceM <= radius)
    .sort((a, b) => a.distanceM - b.distanceM);

  // Variasi deterministik berbasis koordinat agar tiap kandidat unik & konsisten
  const seed = Math.abs(Math.sin(candidate.lat * 1000 + candidate.lng * 500));
  const radiusFactor = radius === 500 ? 6 : radius === 1000 ? 0 : -5;
  const strongCompetitors = nearbyCompetitors.filter((c) => c.rating >= 4.2).length;

  const demandScore = clamp(72 + seed * 18 + (radius === 2000 ? 6 : radius === 1000 ? 2 : -4));
  const pressureScore = clamp(82 - nearbyCompetitors.length * 11 - strongCompetitors * 7 + radiusFactor);
  const accessScore = clamp(65 + seed * 22 + (radius === 1000 ? 4 : 0));
  const demoScore = clamp(68 + ((seed * 37) % 1) * 20);
  const gapScore = clamp(70 + (nearbyCompetitors.length === 0 ? 12 : (4 - strongCompetitors) * 4));

  const w = { ...DEFAULT_WEIGHTS, ...(customWeights || {}) };
  const weightSum = Object.values(w).reduce((acc, v) => acc + v, 0) || 1;

  const breakdown = [
    {
      key: 'demand',
      label: 'Potensi permintaan',
      score: demandScore,
      weight: w.demand / weightSum,
      description: 'Estimasi kepadatan penduduk, pusat aktivitas, dan volume ulasan kuliner dalam radius terpilih.',
    },
    {
      key: 'competitorPressure',
      label: 'Tekanan kompetitor',
      score: pressureScore,
      weight: w.competitorPressure / weightSum,
      description: 'Makin sedikit kompetitor ber-rating tinggi (≥4.2) di dalam radius, makin tinggi skor ini.',
    },
    {
      key: 'accessibility',
      label: 'Aksesibilitas lokasi',
      score: accessScore,
      weight: w.accessibility / weightSum,
      description: 'Kedekatan dengan jalan utama, persimpangan strategis, dan kemudahan akses kendaraan.',
    },
    {
      key: 'demographicMatch',
      label: 'Kecocokan demografi',
      score: demoScore,
      weight: w.demographicMatch / weightSum,
      description: 'Kesesuaian profil area sekitar dengan target segmen kuliner bakso UMKM.',
    },
    {
      key: 'marketGap',
      label: 'Celah pasar',
      score: gapScore,
      weight: w.marketGap / weightSum,
      description: 'Selisih kepuasan aspek (rasa, harga, pelayanan, tempat) antara Lintang Bakso dan kompetitor radius ini.',
    },
  ];

  const totalScore = Math.round(
    breakdown.reduce((sum, item) => sum + item.score * item.weight, 0)
  );

  // Hitung rata-rata sentimen aspek kompetitor di dalam radius (atau semua jika kosong)
  const sampleCompetitors = nearbyCompetitors.length > 0 ? nearbyCompetitors : competitorsWithDist;
  const avgAspect = (aspectKey) => {
    const sum = sampleCompetitors.reduce(
      (acc, c) => acc + ((c.aspectScores?.[aspectKey] ?? 3.9) / 5),
      0
    );
    return Number((sum / sampleCompetitors.length).toFixed(2));
  };

  return {
    candidateId,
    radius,
    totalScore,
    label: getScoreLabelText(totalScore),
    breakdown,
    aspectGap: [
      { aspect: 'rasa', label: 'Rasa', ours: 0.84, competitors: avgAspect('rasa') },
      { aspect: 'harga', label: 'Harga', ours: 0.74, competitors: avgAspect('harga') },
      { aspect: 'pelayanan', label: 'Pelayanan', ours: 0.80, competitors: avgAspect('pelayanan') },
      { aspect: 'tempat', label: 'Tempat', ours: 0.68, competitors: avgAspect('tempat') },
    ],
    nearbyCompetitors,
  };
}

function mockInsight(candidateId, radius = 1000) {
  const analysis = mockAnalysis(candidateId, radius);
  const compCount = analysis.nearbyCompetitors.length;
  return {
    candidateId,
    fallback: false,
    summary: `Berdasarkan analisis radius ${radius >= 1000 ? `${radius / 1000} km` : `${radius} m`}, lokasi ini memperoleh skor ${analysis.totalScore}/100 (${analysis.label}) dengan ${compCount} kompetitor terdeteksi di sekitarnya.`,
    opportunities:
      'Aspek pelayanan dan kualitas rasa Lintang Bakso konsisten unggul di atas rata-rata kompetitor lokal. Keunggulan ini dapat ditonjolkan melalui promo pembukaan dan layanan cepat saji.',
    risks:
      compCount >= 2
        ? 'Terdapat beberapa warung bakso mapan di sekitar titik ini dengan harga bersaing. Perlu menjaga efisiensi porsi dan biaya sewa lokasi.'
        : 'Data kompetitor di radius terdekat relatif minim sehingga tingkat permintaan riil perlu diverifikasi langsung.',
    fieldVerification:
      'Lakukan observasi langsung pada jam makan siang (11.30–13.30) dan malam (18.00–20.30) untuk mengecek arus lalu lintas, parkir motor/mobil, serta estimasi biaya sewa ruko.',
  };
}

// ─── Helper Request dengan Fallback Mock Terkendali ──────────────────────────

async function requestWithFallback(fn, mockFn) {
  if (isMockMode) {
    return mockFn();
  }
  try {
    return await fn();
  } catch (err) {
    // Hanya fallback ke mock jika server tidak terjangkau (Network Error)
    if (!err.response) {
      console.warn('Backend offline, beralih ke mock data:', err.message);
      return mockFn();
    }
    throw err;
  }
}

// ─── API Functions ───────────────────────────────────────────────────────────

export async function getMapData() {
  return requestWithFallback(
    async () => {
      const res = await api.get('/expansion/map-data');
      return res.data?.data ?? res.data;
    },
    () => MOCK_MAP_DATA
  );
}

export async function listCandidates() {
  return requestWithFallback(
    async () => {
      const res = await api.get('/expansion/candidates');
      return res.data?.data ?? res.data;
    },
    () => [...mockCandidates]
  );
}

export async function addCandidate(body) {
  return requestWithFallback(
    async () => {
      const res = await api.post('/expansion/candidates', body);
      return res.data?.data ?? res.data;
    },
    () => {
      const newC = { id: nextId++, ...body, addedAt: new Date().toISOString() };
      mockCandidates.push(newC);
      return newC;
    }
  );
}

export async function deleteCandidate(id) {
  return requestWithFallback(
    async () => {
      const res = await api.delete(`/expansion/candidates/${id}`);
      return res.data;
    },
    () => {
      mockCandidates = mockCandidates.filter((c) => c.id !== id);
      return { status: 'success' };
    }
  );
}

export async function analyzeCandidate(id, body = {}) {
  return requestWithFallback(
    async () => {
      const res = await api.post(`/expansion/candidates/${id}/analyze`, body);
      return res.data?.data ?? res.data;
    },
    async () => {
      await new Promise((r) => setTimeout(r, 350));
      return mockAnalysis(id, body.radius ?? 1000, body.weights ?? null);
    }
  );
}

export async function compareCandidates(ids, radius = 1000, weights = null) {
  return requestWithFallback(
    async () => {
      const res = await api.get(`/expansion/compare?ids=${ids.join(',')}`);
      return res.data?.data ?? res.data;
    },
    () =>
      ids.map((id) => ({
        candidate: mockCandidates.find((c) => c.id === id) ?? { id, label: `Kandidat ${id}` },
        analysis: mockAnalysis(id, radius, weights),
      }))
  );
}

export async function generateInsight(id, body = {}) {
  return requestWithFallback(
    async () => {
      // Timeout 60 detik agar proses scraping ulasan kompetitor via Apify + analisis LLM tidak terputus
      const res = await api.post(`/expansion/candidates/${id}/insight`, body, {
        timeout: 60000,
      });
      return res.data?.data ?? res.data;
    },
    async () => {
      await new Promise((r) => setTimeout(r, 900));
      return mockInsight(id, body.radius ?? 1000);
    }
  );
}

export async function geocodeAddress(q) {
  return requestWithFallback(
    async () => {
      const res = await api.get('/expansion/geocode', { params: { q } });
      return res.data?.data ?? res.data;
    },
    async () => {
      await new Promise((r) => setTimeout(r, 250));
      const keyword = q.trim().toLowerCase();
      const matched = MOCK_SURABAYA_PLACES.filter((p) =>
        p.label.toLowerCase().includes(keyword)
      );
      if (matched.length > 0) return matched.slice(0, 5);
      return MOCK_SURABAYA_PLACES.slice(0, 3).map((p) => ({
        ...p,
        label: `${q.trim()} — ${p.label}`,
      }));
    }
  );
}
