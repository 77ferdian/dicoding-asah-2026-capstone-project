const pool = require('../../utils/dbPool');

/**
 * Repository untuk persistensi kandidat dan hasil analisis ekspansi cabang
 * pada schema analytics (analytics.expansion_candidates & analytics.expansion_analyses).
 */
class ExpansionRepository {
  async listCandidates(userId = null) {
    const query = userId
      ? `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM analytics.expansion_candidates
         WHERE user_id = $1 OR user_id IS NULL
         ORDER BY created_at DESC`
      : `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM analytics.expansion_candidates
         ORDER BY created_at DESC`;
    const params = userId ? [userId] : [];
    const res = await pool.query(query, params);
    return res.rows;
  }

  async addCandidate({ userId = null, label, lat, lng, placeId = null }) {
    // Cek validitas user_id di public.users agar FK tidak gagal saat token test dipakai
    let validUserId = null;
    if (userId) {
      const userCheck = await pool.query('SELECT id FROM public.users WHERE id = $1', [userId]);
      if (userCheck.rows.length > 0) {
        validUserId = userId;
      }
    }

    const res = await pool.query(
      `INSERT INTO analytics.expansion_candidates (user_id, label, place_id, lat, lng, status)
       VALUES ($1, $2, $3, $4, $5, 'saved')
       RETURNING id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"`,
      [validUserId, label, placeId, lat, lng]
    );
    return res.rows[0];
  }

  async getCandidateById(id, userId = null) {
    const query = userId
      ? `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM analytics.expansion_candidates
         WHERE id = $1 AND (user_id = $2 OR user_id IS NULL)`
      : `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM analytics.expansion_candidates
         WHERE id = $1`;
    const params = userId ? [id, userId] : [id];
    const res = await pool.query(query, params);
    return res.rows[0] || null;
  }

  async deleteCandidate(id, userId = null) {
    const query = userId
      ? `DELETE FROM analytics.expansion_candidates
         WHERE id = $1 AND (user_id = $2 OR user_id IS NULL)
         RETURNING id`
      : `DELETE FROM analytics.expansion_candidates WHERE id = $1 RETURNING id`;
    const params = userId ? [id, userId] : [id];
    const res = await pool.query(query, params);
    return res.rowCount > 0;
  }

  async getPersistentCache(cacheKey) {
    const res = await pool.query(
      `SELECT response
       FROM public.ai_cache
       WHERE cache_key = $1 AND expires_at > NOW()
       LIMIT 1`,
      [cacheKey]
    );
    return res.rows[0]?.response || null;
  }

  async setPersistentCache(cacheKey, payload, ttlSeconds = 604800) {
    await pool.query(
      `INSERT INTO public.ai_cache (cache_key, response, expires_at)
       VALUES ($1, $2::jsonb, NOW() + ($3 * INTERVAL '1 second'))
       ON CONFLICT (cache_key) DO UPDATE
         SET response = EXCLUDED.response,
             created_at = NOW(),
             expires_at = EXCLUDED.expires_at`,
      [cacheKey, JSON.stringify(payload), ttlSeconds]
    );
  }

  async getLatestAnalysis(candidateId, radius = 1000, maxAgeDays = 7) {
    const res = await pool.query(
      `SELECT id, candidate_id, radius_m, total_score, score_label,
              breakdown, aspect_gap, nearby_competitors, ai_recommendation, analyzed_at
       FROM analytics.expansion_analyses
       WHERE candidate_id = $1
         AND radius_m = $2
         AND analyzed_at > NOW() - ($3 * INTERVAL '1 day')
       ORDER BY analyzed_at DESC
       LIMIT 1`,
      [candidateId, radius, maxAgeDays]
    );
    return res.rows[0] || null;
  }

  async saveAnalysis(candidateId, analysis) {
    const radiusM = analysis.radius || 1000;
    const competitors = analysis.nearbyCompetitors || [];
    const avgRating =
      competitors.length > 0
        ? Number(
            (
              competitors.reduce((s, c) => s + (Number(c.rating) || 0), 0) /
              competitors.length
            ).toFixed(2)
          )
        : null;
    const nearestM =
      competitors.length > 0
        ? Math.min(...competitors.map((c) => Number(c.distanceM) || 0))
        : null;

    const existing = await pool.query(
      `SELECT id FROM analytics.expansion_analyses
       WHERE candidate_id = $1 AND radius_m = $2
       ORDER BY analyzed_at DESC
       LIMIT 1`,
      [candidateId, radiusM]
    );

    if (existing.rows.length > 0) {
      await pool.query(
        `UPDATE analytics.expansion_analyses
         SET total_score = $1,
             score_label = $2,
             breakdown = $3::jsonb,
             aspect_gap = $4::jsonb,
             competitor_count = $5,
             avg_competitor_rating = $6,
             nearest_competitor_m = $7,
             nearby_competitors = $8::jsonb
         WHERE id = $9`,
        [
          analysis.totalScore,
          analysis.label,
          JSON.stringify(analysis.breakdown || []),
          JSON.stringify(analysis.aspectGap || []),
          competitors.length,
          avgRating,
          nearestM,
          JSON.stringify(competitors),
          existing.rows[0].id,
        ]
      );
    } else {
      await pool.query(
        `INSERT INTO analytics.expansion_analyses
          (candidate_id, radius_m, total_score, score_label, breakdown, aspect_gap, competitor_count, avg_competitor_rating, nearest_competitor_m, nearby_competitors)
         VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7, $8, $9, $10::jsonb)`,
        [
          candidateId,
          radiusM,
          analysis.totalScore,
          analysis.label,
          JSON.stringify(analysis.breakdown || []),
          JSON.stringify(analysis.aspectGap || []),
          competitors.length,
          avgRating,
          nearestM,
          JSON.stringify(competitors),
        ]
      );
    }

    await pool.query(
      `UPDATE analytics.expansion_candidates SET status = 'analyzed' WHERE id = $1`,
      [candidateId]
    );
  }

  async saveAiRecommendation(candidateId, recommendation, radius = null) {
    const latest = radius
      ? await pool.query(
          `SELECT id FROM analytics.expansion_analyses
           WHERE candidate_id = $1 AND radius_m = $2
           ORDER BY analyzed_at DESC
           LIMIT 1`,
          [candidateId, radius]
        )
      : await pool.query(
          `SELECT id FROM analytics.expansion_analyses
           WHERE candidate_id = $1
           ORDER BY analyzed_at DESC
           LIMIT 1`,
          [candidateId]
        );
    if (latest.rows.length > 0) {
      await pool.query(
        `UPDATE analytics.expansion_analyses SET ai_recommendation = $1::jsonb WHERE id = $2`,
        [JSON.stringify(recommendation), latest.rows[0].id]
      );
    }
  }
}

module.exports = ExpansionRepository;
