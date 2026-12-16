const pool = require('../../utils/dbPool');
const { cacheService } = require('../cache/CacheService');

const CACHE_KEY = 'competitors:benchmarking:v3';

async function fetchPlaceMetaFromGoogle(placeId) {
  const apiKey = process.env.GOOGLE_PLACES_API_KEY;
  if (!apiKey || !placeId) return null;

  const res = await fetch(
    `https://places.googleapis.com/v1/places/${encodeURIComponent(placeId)}?languageCode=id`,
    {
      method: 'GET',
      headers: {
        'X-Goog-Api-Key': apiKey,
        'X-Goog-FieldMask': 'id,formattedAddress,location,rating',
      },
      signal: AbortSignal.timeout(8000),
    }
  );
  if (!res.ok) return null;
  const place = await res.json();
  if (!place?.formattedAddress && !place?.location) return null;

  return {
    address: place.formattedAddress || null,
    lat: place.location?.latitude ?? null,
    lng: place.location?.longitude ?? null,
    rating: place.rating ?? null,
  };
}

class CompetitorsRepository {
  async enrichMissingAddressesInDb() {
    const missing = await pool.query(
      `SELECT id, place_id
       FROM staging.businesses
       WHERE place_id IS NOT NULL
         AND (address IS NULL OR TRIM(address) = '' OR lat IS NULL OR lng IS NULL)`
    );
    if (missing.rows.length === 0) return false;

    let updatedAny = false;
    for (const row of missing.rows) {
      try {
        const meta = await fetchPlaceMetaFromGoogle(row.place_id);
        if (!meta) continue;
        await pool.query(
          `UPDATE staging.businesses
           SET address = COALESCE($1, address),
               lat = COALESCE($2, lat),
               lng = COALESCE($3, lng),
               rating = COALESCE($4, rating),
               updated_at = NOW()
           WHERE id = $5`,
          [meta.address, meta.lat, meta.lng, meta.rating, row.id]
        );
        updatedAny = true;
      } catch {
        // Lewati jika Google Places gagal untuk 1 item, lanjutkan sisanya
      }
    }

    if (updatedAny) {
      await pool.query('REFRESH MATERIALIZED VIEW analytics.mv_business_summary');
    }
    return updatedAny;
  }

  async getBenchmarking() {
    try {
      const cached = await cacheService.get(CACHE_KEY);
      const parsed = JSON.parse(cached);
      const all = [parsed?.mainBusiness, ...(parsed?.competitors || [])].filter(Boolean);
      const hasAllAddresses = all.length > 0 && all.every((b) => Boolean(b.location?.address));
      if (hasAllAddresses) {
        return parsed;
      }
    } catch {
      // Cache miss -> query database
    }

    let payload;
    try {
      // Pastikan alamat & koordinat di staging.businesses terisi dari Google Places API (cukup sekali, tersimpan permanen di DB)
      await this.enrichMissingAddressesInDb();

      // Prioritaskan schema Medallion Analytics (kompetitor dievaluasi via stars & AI pros/cons, bukan ABSA)
      const medallionQuery = `
        SELECT
          m.business_id AS id,
          m.place_id,
          m.business_title AS name,
          m.is_main,
          m.rating::float AS rating,
          m.lat::float AS lat,
          m.lng::float AS lng,
          m.address,
          m.total_reviews,
          m.positive_star_percentage::float AS positive_percentage,
          cs.pros,
          cs.cons
        FROM analytics.mv_business_summary m
        LEFT JOIN LATERAL (
          SELECT pros, cons
          FROM analytics.competitor_ai_summaries s
          WHERE s.business_id = m.business_id
          ORDER BY s.generated_at DESC
          LIMIT 1
        ) cs ON TRUE
        ORDER BY m.is_main DESC, m.business_id ASC
      `;

      const result = await pool.query(medallionQuery);
      const formatMedallion = (row) => ({
        id: row.id,
        placeId: row.place_id || null,
        name: row.name,
        rating: row.rating,
        totalReviews: row.total_reviews || 0,
        positivePercentage: row.positive_percentage || 0,
        location: {
          lat: row.lat,
          lng: row.lng,
          address: row.address,
          placeId: row.place_id || null,
        },
        ...(Array.isArray(row.pros) ? { strengths: row.pros } : {}),
        ...(Array.isArray(row.cons) ? { weaknesses: row.cons } : {}),
      });

      const mainRow = result.rows.find((r) => r.is_main);
      const competitorRows = result.rows.filter((r) => !r.is_main);

      payload = {
        mainBusiness: mainRow ? formatMedallion(mainRow) : null,
        competitors: competitorRows.map(formatMedallion),
      };
    } catch {
      // Fallback ke skema tabel public/compatibility lama bila analytics.mv_business_summary belum ada
      const legacyQuery = `
        SELECT
          b.id,
          b.name,
          b.is_main,
          b.rating::float AS rating,
          b.lat::float AS lat,
          b.lng::float AS lng,
          b.address,
          COUNT(r.id)::int AS total_reviews,
          COUNT(r.id) FILTER (WHERE r.sentiment = 'positive')::int AS positive_reviews
        FROM businesses b
        LEFT JOIN reviews r ON r.business_id = b.id
        GROUP BY b.id
        ORDER BY b.is_main DESC, b.id ASC
      `;

      const result = await pool.query(legacyQuery);
      const formatBusiness = (row) => {
        const totalReviews = row.total_reviews || 0;
        const positivePercentage =
          totalReviews > 0
            ? Number(((row.positive_reviews / totalReviews) * 100).toFixed(1))
            : 0;

        return {
          id: row.id,
          name: row.name,
          rating: row.rating,
          totalReviews,
          positivePercentage,
          location: {
            lat: row.lat,
            lng: row.lng,
            address: row.address,
          },
        };
      };

      const mainRow = result.rows.find((r) => r.is_main);
      const competitorRows = result.rows.filter((r) => !r.is_main);

      payload = {
        mainBusiness: mainRow ? formatBusiness(mainRow) : null,
        competitors: competitorRows.map(formatBusiness),
      };
    }

    await cacheService.set(CACHE_KEY, JSON.stringify(payload), 3600);
    return payload;
  }
}

module.exports = CompetitorsRepository;
