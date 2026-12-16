const fs = require('fs');
const path = require('path');

require('dotenv').config({ path: path.resolve(__dirname, '../../.env') });
const pool = require('../../src/utils/dbPool');
const { cacheService } = require('../../src/services/cache/CacheService');

const DATA_DIR = path.resolve(
  __dirname,
  '../../../Asah Doc/dashboard_final_package-20261207T124117Z-1-001/dashboard_final_package/data'
);

/**
 * Koordinat & alamat terverifikasi Google Places API berdasarkan placeId resmi dataset.
 */
const KNOWN_PLACES_METADATA = {
  ChIJHzk2Xk_71y0RP_-DtaUrqB8: {
    lat: -7.3175289,
    lng: 112.722269,
    address: 'Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya, Jawa Timur 60232',
  },
  ChIJ3_Wqt2371y0R4DMeW-VeAGU: {
    lat: -7.2922527,
    lng: 112.781058,
    address: 'Jl. Dr. Ir. H. Soekarno, Klampis Ngasem, Kec. Sukolilo, Surabaya, Jawa Timur 60117',
  },
  ChIJ8Z0YKhL81y0R8grZSjIIflU: {
    lat: -7.2843461,
    lng: 112.7005948,
    address: 'Jl. Raya Darmo Baru Barat No.19-I, Sonokwijenan, Kec. Sukomanunggal, Surabaya, Jawa Timur 60189',
  },
  ChIJl97saQz81y0RLkToSynTwVU: {
    lat: -7.2842517,
    lng: 112.7082558,
    address: 'Jl. Raya Dukuh Kupang Barat No.111A, Dukuh Kupang, Kec. Dukuhpakis, Surabaya, Jawa Timur 60189',
  },
  ChIJdStktFj51y0RBYutK2lYa6I: {
    lat: -7.259215,
    lng: 112.7316017,
    address: 'Jl. Anjasmoro No.5b, Sawahan, Kec. Sawahan, Surabaya, Jawa Timur 60251',
  },
  ChIJy0Sdzr371y0Rna2cPzA1jbQ: {
    lat: -7.2926469,
    lng: 112.7417471,
    address: 'Jl. Darmokali No.1E, Darmo, Kec. Wonokromo, Surabaya, Jawa Timur 60241',
  },
};

/**
 * Parser CSV RFC-4180 (mendukung kutip ganda "", koma dalam kutip, dan newline dalam kutip).
 */
function parseCsv(content) {
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;

  for (let i = 0; i < content.length; i += 1) {
    const ch = content[i];
    const next = content[i + 1];

    if (inQuotes) {
      if (ch === '"' && next === '"') {
        field += '"';
        i += 1;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ',') {
      row.push(field);
      field = '';
    } else if (ch === '\r' && next === '\n') {
      row.push(field);
      rows.push(row);
      row = [];
      field = '';
      i += 1;
    } else if (ch === '\n' || ch === '\r') {
      row.push(field);
      rows.push(row);
      row = [];
      field = '';
    } else {
      field += ch;
    }
  }

  if (field.length > 0 || row.length > 0) {
    row.push(field);
    rows.push(row);
  }

  if (rows.length === 0) return [];
  const headers = rows[0].map((h) => h.trim());
  const records = [];
  for (let r = 1; r < rows.length; r += 1) {
    const values = rows[r];
    if (values.length === 1 && values[0] === '') continue;
    const obj = {};
    for (let c = 0; c < headers.length; c += 1) {
      obj[headers[c]] = values[c] !== undefined ? values[c] : '';
    }
    records.push(obj);
  }
  return records;
}

function mapAbsaLabel(mentionedRaw, statusRaw, sentimentRaw) {
  const mentioned = String(mentionedRaw).toLowerCase() === 'true';
  const status = String(statusRaw || '').trim().toUpperCase();
  const sentiment = String(sentimentRaw || '').trim().toUpperCase();

  if (!mentioned || status === 'NOT_MENTIONED') return 'not_mentioned';
  if (sentiment === 'POSITIVE') return 'positive';
  if (sentiment === 'NEGATIVE') return 'negative';
  return 'uncertain';
}

function parseConfidence(raw) {
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0) return 0;
  return Number(Math.min(1, n).toFixed(4));
}

async function seedFromPackage() {
  const bizCsvPath = path.join(DATA_DIR, 'business_summary.csv');
  const revCsvPath = path.join(DATA_DIR, 'historical_reviews.csv');

  if (!fs.existsSync(bizCsvPath) || !fs.existsSync(revCsvPath)) {
    throw new Error(`Dataset CSV tidak ditemukan di: ${DATA_DIR}`);
  }

  console.log('Membaca dataset CSV final package...');
  const bizRows = parseCsv(fs.readFileSync(bizCsvPath, 'utf8'));
  const reviewRows = parseCsv(fs.readFileSync(revCsvPath, 'utf8'));
  console.log(`Terbaca ${bizRows.length} bisnis dan ${reviewRows.length} ulasan.`);

  const summaryByTitle = new Map(bizRows.map((b) => [b.business_title, b]));

  // Catat ingestion run
  const runRes = await pool.query(
    `INSERT INTO raw.ingestion_runs (source, search_query, total_records, status)
     VALUES ('csv_import', 'dashboard_final_package/data', $1, 'running')
     RETURNING id`,
    [reviewRows.length]
  );
  const runId = runRes.rows[0].id;

  try {
    // 1. Kumpulkan & upsert 6 bisnis ke staging.businesses
    const uniqueBusinesses = new Map();
    for (const r of reviewRows) {
      if (r.placeId && r.business_title && !uniqueBusinesses.has(r.placeId)) {
        uniqueBusinesses.set(r.placeId, r.business_title);
      }
    }

    const businessIdByPlaceId = new Map();
    for (const [placeId, name] of uniqueBusinesses.entries()) {
      const summary = summaryByTitle.get(name);
      const isMain = name.trim().toLowerCase() === 'bakso lintang';
      const rating = summary?.average_stars
        ? Number(Number(summary.average_stars).toFixed(1))
        : null;
      const reviewsCount = summary?.total_reviews ? parseInt(summary.total_reviews, 10) : 0;
      const locMeta = KNOWN_PLACES_METADATA[placeId] || {};

      const res = await pool.query(
        `INSERT INTO staging.businesses (place_id, name, is_main, rating, reviews_count, lat, lng, address, source)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'csv_import')
         ON CONFLICT (place_id) DO UPDATE
           SET name = EXCLUDED.name,
               is_main = EXCLUDED.is_main,
               rating = EXCLUDED.rating,
               reviews_count = EXCLUDED.reviews_count,
               lat = COALESCE(EXCLUDED.lat, staging.businesses.lat),
               lng = COALESCE(EXCLUDED.lng, staging.businesses.lng),
               address = COALESCE(EXCLUDED.address, staging.businesses.address),
               updated_at = NOW()
         RETURNING id`,
        [
          placeId,
          name,
          isMain,
          rating,
          reviewsCount,
          locMeta.lat ?? null,
          locMeta.lng ?? null,
          locMeta.address ?? null,
        ]
      );
      businessIdByPlaceId.set(placeId, res.rows[0].id);
    }
    console.log(`✅ ${businessIdByPlaceId.size} bisnis tersimpan ke staging.businesses.`);

    // 2. Batch insert ke staging.reviews_cleaned (500 baris per batch)
    const BATCH_SIZE = 500;
    for (let i = 0; i < reviewRows.length; i += BATCH_SIZE) {
      const batch = reviewRows.slice(i, i + BATCH_SIZE);
      const values = [];
      const placeholders = [];
      let pIdx = 1;

      for (const r of batch) {
        const businessId = businessIdByPlaceId.get(r.placeId);
        if (!businessId || !r.reviewId) continue;

        const hasText = String(r.has_text).toLowerCase() === 'true' && r.review_text.trim().length > 0;
        const cleanText = hasText ? r.review_text.trim() : null;
        const originalText = r.review_text ? r.review_text : null;
        const cleaningStatus = hasText ? 'cleaned' : 'no_text';
        const parsedStars = parseInt(r.stars, 10);
        const stars = Number.isInteger(parsedStars) && parsedStars >= 1 && parsedStars <= 5 ? parsedStars : null;
        const publishedAt = r.review_date ? new Date(r.review_date) : null;
        const validPublishedAt = publishedAt && !Number.isNaN(publishedAt.getTime()) ? publishedAt.toISOString() : null;
        const reviewDate = validPublishedAt ? validPublishedAt.slice(0, 10) : null;

        placeholders.push(
          `($${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++})`
        );
        values.push(
          businessId,
          r.reviewId,
          stars,
          originalText,
          cleanText,
          validPublishedAt,
          reviewDate,
          cleaningStatus
        );
      }

      if (placeholders.length > 0) {
        await pool.query(
          `INSERT INTO staging.reviews_cleaned
            (business_id, external_review_id, stars, original_text, clean_text, published_at, review_date, cleaning_status)
           VALUES ${placeholders.join(', ')}
           ON CONFLICT (external_review_id) DO NOTHING`,
          values
        );
      }
    }
    console.log('✅ Ulasan tersimpan ke staging.reviews_cleaned.');

    // Ambil mapping external_review_id -> staging_review_id
    const silverMapRes = await pool.query(
      `SELECT id, business_id, external_review_id FROM staging.reviews_cleaned`
    );
    const silverByExtId = new Map(
      silverMapRes.rows.map((row) => [row.external_review_id, row])
    );

    // 3. Insert ABSA khusus Bakso Lintang (has_absa == True) ke analytics.review_absa_runs & analytics.review_aspect_sentiments
    const absaRows = reviewRows.filter(
      (r) =>
        r.business_title.trim().toLowerCase() === 'bakso lintang' &&
        String(r.has_absa).toLowerCase() === 'true'
    );

    for (let i = 0; i < absaRows.length; i += BATCH_SIZE) {
      const batch = absaRows.slice(i, i + BATCH_SIZE);
      const values = [];
      const placeholders = [];
      let pIdx = 1;

      for (const r of batch) {
        const staging = silverByExtId.get(r.reviewId);
        if (!staging) continue;
        placeholders.push(`($${pIdx++}, $${pIdx++}, 'teacher_pseudo_v1', TRUE)`);
        values.push(staging.id, staging.business_id);
      }

      if (placeholders.length > 0) {
        await pool.query(
          `INSERT INTO analytics.review_absa_runs
            (staging_review_id, business_id, model_version, is_active)
           VALUES ${placeholders.join(', ')}
           ON CONFLICT (staging_review_id, model_version) DO NOTHING`,
          values
        );
      }
    }

    const runsMapRes = await pool.query(
      `SELECT id, staging_review_id, business_id FROM analytics.review_absa_runs WHERE is_active = TRUE`
    );
    const runBySilverId = new Map(
      runsMapRes.rows.map((row) => [row.staging_review_id, row])
    );

    const ASPECTS = ['rasa', 'harga', 'pelayanan', 'tempat'];
    const aspectValuesBatch = [];
    for (const r of absaRows) {
      const staging = silverByExtId.get(r.reviewId);
      if (!staging) continue;
      const absaRun = runBySilverId.get(staging.id);
      if (!absaRun) continue;

      for (const asp of ASPECTS) {
        const label = mapAbsaLabel(
          r[`absa_mentioned_${asp}`],
          r[`absa_pseudo_label_status_${asp}`],
          r[`absa_sentiment_${asp}`]
        );
        const confidence = parseConfidence(r[`absa_teacher_confidence_${asp}`]);
        aspectValuesBatch.push([
          absaRun.id,
          staging.id,
          staging.business_id,
          asp,
          label,
          confidence,
        ]);
      }
    }

    for (let i = 0; i < aspectValuesBatch.length; i += BATCH_SIZE) {
      const slice = aspectValuesBatch.slice(i, i + BATCH_SIZE);
      const values = [];
      const placeholders = [];
      let pIdx = 1;

      for (const item of slice) {
        placeholders.push(
          `($${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++}, $${pIdx++})`
        );
        values.push(...item);
      }

      await pool.query(
        `INSERT INTO analytics.review_aspect_sentiments
          (absa_run_id, staging_review_id, business_id, aspect, label, confidence)
         VALUES ${placeholders.join(', ')}
         ON CONFLICT (absa_run_id, aspect) DO NOTHING`,
        values
      );
    }
    console.log(`✅ ${absaRows.length} ulasan ABSA Bakso Lintang tersimpan ke analytics.`);

    // 4. Refresh Materialized Views & catat pipeline run
    await pool.query(`REFRESH MATERIALIZED VIEW analytics.mv_business_summary`);
    await pool.query(`REFRESH MATERIALIZED VIEW analytics.mv_daily_aggregation`);
    await pool.query(`REFRESH MATERIALIZED VIEW analytics.mv_daily_sentiment`);

    await pool.query(
      `UPDATE raw.ingestion_runs SET status = 'success', finished_at = NOW() WHERE id = $1`,
      [runId]
    );

    await pool.query(
      `INSERT INTO analytics.pipeline_runs (pipeline_name, model_version, total_reviews, absa_reviews, status)
       VALUES ('csv_final_package_seed', 'teacher_pseudo_v1', $1, $2, 'success')`,
      [reviewRows.length, absaRows.length]
    );

    // Invalidasi cache Redis bila ada
    await cacheService.delete('competitors:benchmarking');
    await cacheService.delete('reviews:summary:all:none:none');

    console.log('✅ Materialized Views berhasil di-refresh! Dataset siap dipakai.');
  } catch (err) {
    await pool.query(
      `UPDATE raw.ingestion_runs SET status = 'failed', error_message = $1, finished_at = NOW() WHERE id = $2`,
      [err.message, runId]
    );
    throw err;
  } finally {
    await cacheService.disconnect();
    await pool.end();
  }
}

seedFromPackage().catch((err) => {
  console.error('❌ Gagal migrasi dataset CSV:', err);
  process.exit(1);
});
