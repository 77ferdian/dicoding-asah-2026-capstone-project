const pool = require('../../utils/dbPool');
const { cacheService } = require('../cache/CacheService');

const CACHE_KEY = 'competitors:benchmarking';

class CompetitorsRepository {
  async getBenchmarking() {
    try {
      const cached = await cacheService.get(CACHE_KEY);
      return JSON.parse(cached);
    } catch {
      // Cache miss -> query database
    }

    let payload;
    try {
      // Prioritaskan schema Medallion Gold (kompetitor dievaluasi via stars & AI pros/cons, bukan ABSA)
      const medallionQuery = `
        SELECT
          m.business_id AS id,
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
        FROM gold.mv_business_summary m
        LEFT JOIN LATERAL (
          SELECT pros, cons
          FROM gold.competitor_ai_summaries s
          WHERE s.business_id = m.business_id
          ORDER BY s.generated_at DESC
          LIMIT 1
        ) cs ON TRUE
        ORDER BY m.is_main DESC, m.business_id ASC
      `;

      const result = await pool.query(medallionQuery);
      const formatMedallion = (row) => ({
        id: row.id,
        name: row.name,
        rating: row.rating,
        totalReviews: row.total_reviews || 0,
        positivePercentage: row.positive_percentage || 0,
        location: {
          lat: row.lat,
          lng: row.lng,
          address: row.address,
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
      // Fallback ke skema tabel public/compatibility lama bila gold.mv_business_summary belum ada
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
