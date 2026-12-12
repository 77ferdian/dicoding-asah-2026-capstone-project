const pool = require('../../utils/dbPool');

/**
 * Repository untuk persistensi sesi & riwayat percakapan chatbot AI
 * pada public.ai_chat_sessions dan public.ai_chat_messages.
 */
class AiChatRepository {
  async saveTurn({ userId, question, aspect = null, timeRange = null, responseData }) {
    if (!userId) return null;
    try {
      const userRes = await pool.query('SELECT id FROM public.users WHERE id = $1', [userId]);
      if (userRes.rows.length === 0) {
        return null;
      }

      // Cari sesi terbaru milik user atau buat baru
      let sessionRes = await pool.query(
        `SELECT id FROM public.ai_chat_sessions
         WHERE user_id = $1
         ORDER BY updated_at DESC
         LIMIT 1`,
        [userId]
      );

      let sessionId;
      if (sessionRes.rows.length === 0) {
        const title = String(question || 'Percakapan AI').slice(0, 100);
        const created = await pool.query(
          `INSERT INTO public.ai_chat_sessions (user_id, title)
           VALUES ($1, $2)
           RETURNING id`,
          [userId, title]
        );
        sessionId = created.rows[0].id;
      } else {
        sessionId = sessionRes.rows[0].id;
        await pool.query(
          `UPDATE public.ai_chat_sessions SET updated_at = NOW() WHERE id = $1`,
          [sessionId]
        );
      }

      // Simpan pesan user
      await pool.query(
        `INSERT INTO public.ai_chat_messages (session_id, role, message_text, aspect, time_range)
         VALUES ($1, 'user', $2, $3, $4)`,
        [sessionId, question, aspect, timeRange]
      );

      // Simpan respons assistant
      await pool.query(
        `INSERT INTO public.ai_chat_messages
          (session_id, role, message_text, aspect, time_range, intent, evidence, executive_summary, recommendations, statistik, is_cached)
         VALUES ($1, 'assistant', $2, $3, $4, $5, $6::jsonb, $7, $8::jsonb, $9::jsonb, $10)`,
        [
          sessionId,
          responseData.answer || responseData.executiveSummary || '',
          aspect,
          timeRange,
          responseData.intent || null,
          JSON.stringify(responseData.evidence || []),
          responseData.executiveSummary || null,
          JSON.stringify(responseData.actionableRecommendations || []),
          responseData.statistik ? JSON.stringify(responseData.statistik) : null,
          Boolean(responseData.cached),
        ]
      );

      return sessionId;
    } catch {
      // Best-effort persistence: jangan gagalkan respons chat bila DB offline/belum dimigrasi
      return null;
    }
  }

  async getHistoryByUser(userId, limit = 30) {
    if (!userId) return [];
    try {
      const res = await pool.query(
        `SELECT m.id, m.role, m.message_text AS text, m.aspect, m.time_range AS "timeRange",
                m.intent, m.evidence, m.executive_summary AS "executiveSummary",
                m.recommendations AS "actionableRecommendations", m.statistik,
                m.is_cached AS cached, m.created_at AS "createdAt"
         FROM public.ai_chat_messages m
         JOIN public.ai_chat_sessions s ON s.id = m.session_id
         WHERE s.user_id = $1
         ORDER BY m.created_at DESC
         LIMIT $2`,
        [userId, limit]
      );
      return res.rows.reverse();
    } catch {
      return [];
    }
  }
}

module.exports = AiChatRepository;
