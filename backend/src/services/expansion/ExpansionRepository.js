const pool = require('../../utils/dbPool');

/**
 * Repository untuk persistensi kandidat dan hasil analisis ekspansi cabang
 * pada schema gold (gold.expansion_candidates & gold.expansion_analyses).
 */
class ExpansionRepository {
  async listCandidates(userId = null) {
    const query = userId
      ? `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM gold.expansion_candidates
         WHERE user_id = $1 OR user_id IS NULL
         ORDER BY created_at DESC`
      : `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM gold.expansion_candidates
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
      `INSERT INTO gold.expansion_candidates (user_id, label, place_id, lat, lng, status)
       VALUES ($1, $2, $3, $4, $5, 'saved')
       RETURNING id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"`,
      [validUserId, label, placeId, lat, lng]
    );
    return res.rows[0];
  }

  async getCandidateById(id, userId = null) {
    const query = userId
      ? `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM gold.expansion_candidates
         WHERE id = $1 AND (user_id = $2 OR user_id IS NULL)`
      : `SELECT id, user_id, label, place_id, lat::float AS lat, lng::float AS lng, status, created_at AS "addedAt"
         FROM gold.expansion_candidates
         WHERE id = $1`;
    const params = userId ? [id, userId] : [id];
    const res = await pool.query(query, params);
    return res.rows[0] || null;
  }

  async deleteCandidate(id, userId = null) {
    const query = userId
      ? `DELETE FROM gold.expansion_candidates
         WHERE id = $1 AND (user_id = $2 OR user_id IS NULL)
         RETURNING id`
      : `DELETE FROM gold.expansion_candidates WHERE id = $1 RETURNING id`;
    const params = userId ? [id, userId] : [id];
    const res = await pool.query(query, params);
    return res.rowCount > 0;
  }

  async saveAnalysis(candidateId, analysis) {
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

    await pool.query(
      `INSERT INTO gold.expansion_analyses
        (candidate_id, radius_m, total_score, score_label, breakdown, aspect_gap, competitor_count, avg_competitor_rating, nearest_competitor_m, nearby_competitors)
       VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7, $8, $9, $10::jsonb)`,
      [
        candidateId,
        analysis.radius || 1000,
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

    await pool.query(
      `UPDATE gold.expansion_candidates SET status = 'analyzed' WHERE id = $1`,
      [candidateId]
    );
  }

  async saveAiRecommendation(candidateId, recommendation) {
    const latest = await pool.query(
      `SELECT id FROM gold.expansion_analyses
       WHERE candidate_id = $1
       ORDER BY analyzed_at DESC
       LIMIT 1`,
      [candidateId]
    );
    if (latest.rows.length > 0) {
      await pool.query(
        `UPDATE gold.expansion_analyses SET ai_recommendation = $1::jsonb WHERE id = $2`,
        [JSON.stringify(recommendation), latest.rows[0].id]
      );
    }
  }
}

module.exports = ExpansionRepository;
