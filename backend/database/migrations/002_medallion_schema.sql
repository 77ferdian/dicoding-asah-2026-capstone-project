-- ============================================================
-- LINTANG BAKSO DB - Medallion Architecture Schema Migration
-- Tim A26-CS065 | Asah 2026
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

-- ============================================================
-- 1. OPERATIONAL LAYER (schema: public)
-- ============================================================
CREATE TABLE IF NOT EXISTS public.users (
  id         VARCHAR(50)  PRIMARY KEY DEFAULT 'user-' || substr(md5(random()::text), 1, 12),
  username   VARCHAR(100) UNIQUE NOT NULL,
  password   VARCHAR(255) NOT NULL,
  fullname   VARCHAR(255) NOT NULL,
  created_at TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.authentications (
  token TEXT NOT NULL PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS public.ai_cache (
  id         SERIAL       PRIMARY KEY,
  cache_key  VARCHAR(255) UNIQUE NOT NULL,
  response   JSONB        NOT NULL,
  created_at TIMESTAMPTZ  DEFAULT NOW(),
  expires_at TIMESTAMPTZ  NOT NULL
);

CREATE TABLE IF NOT EXISTS public.ai_chat_sessions (
  id         UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id    VARCHAR(50)  NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  title      VARCHAR(255),
  created_at TIMESTAMPTZ  DEFAULT NOW(),
  updated_at TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.ai_chat_messages (
  id                BIGSERIAL   PRIMARY KEY,
  session_id        UUID        NOT NULL REFERENCES public.ai_chat_sessions(id) ON DELETE CASCADE,
  role              VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),
  message_text      TEXT        NOT NULL,
  aspect            VARCHAR(20) CHECK (aspect IN ('rasa', 'harga', 'pelayanan', 'tempat')),
  time_range        VARCHAR(30),
  intent            VARCHAR(40) CHECK (intent IN ('tanya_sentimen', 'minta_saran_bisnis', 'analisis_kompetitor', 'di_luar_konteks')),
  evidence          JSONB       DEFAULT '[]'::jsonb,
  executive_summary TEXT,
  recommendations   JSONB       DEFAULT '[]'::jsonb,
  statistik         JSONB,
  is_cached         BOOLEAN     DEFAULT FALSE,
  created_at        TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_cache_expires       ON public.ai_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user     ON public.ai_chat_sessions(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session  ON public.ai_chat_messages(session_id, created_at ASC);

-- ============================================================
-- 2. RAW LAYER (Raw Scraping & API Landing Zone)
-- ============================================================
CREATE TABLE IF NOT EXISTS raw.ingestion_runs (
  id            UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
  source        VARCHAR(50)  NOT NULL CHECK (source IN ('apify_gmaps', 'google_places_api', 'csv_import')),
  external_id   VARCHAR(150),
  search_query  TEXT,
  total_records INTEGER      DEFAULT 0,
  status        VARCHAR(30)  NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'success', 'failed')),
  error_message TEXT,
  started_at    TIMESTAMPTZ  DEFAULT NOW(),
  finished_at   TIMESTAMPTZ
);

-- Catatan privasi: hapus field PII (name, reviewerPhotoUrl, reviewerUrl) sebelum insert ke raw_payload.
CREATE TABLE IF NOT EXISTS raw.raw_apify_reviews (
  id                 BIGSERIAL    PRIMARY KEY,
  ingestion_run_id   UUID         REFERENCES raw.ingestion_runs(id) ON DELETE SET NULL,
  external_review_id VARCHAR(150) NOT NULL,
  place_id           VARCHAR(150) NOT NULL,
  reviewer_anon_id   VARCHAR(64),
  scraped_at         TIMESTAMPTZ,
  raw_payload        JSONB        NOT NULL,
  ingested_at        TIMESTAMPTZ  DEFAULT NOW(),
  CONSTRAINT uq_raw_apify_review UNIQUE (external_review_id, scraped_at)
);

CREATE TABLE IF NOT EXISTS raw.raw_google_places (
  id               BIGSERIAL    PRIMARY KEY,
  ingestion_run_id UUID         REFERENCES raw.ingestion_runs(id) ON DELETE SET NULL,
  endpoint_type    VARCHAR(50)  NOT NULL,
  query_text       TEXT,
  query_lat        NUMERIC(10,7),
  query_lng        NUMERIC(10,7),
  radius_m         INTEGER,
  place_id         VARCHAR(150),
  raw_payload      JSONB        NOT NULL,
  fetched_at       TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_raw_apify_place_id  ON raw.raw_apify_reviews(place_id);
CREATE INDEX IF NOT EXISTS idx_raw_apify_review_id ON raw.raw_apify_reviews(external_review_id);
CREATE INDEX IF NOT EXISTS idx_raw_places_place_id ON raw.raw_google_places(place_id);

-- ============================================================
-- 3. STAGING LAYER (Semi-Cleaned, Terpadu & Teranonimkan)
-- ============================================================
CREATE TABLE IF NOT EXISTS staging.businesses (
  id                  SERIAL       PRIMARY KEY,
  place_id            VARCHAR(150) UNIQUE NOT NULL,
  cid                 NUMERIC(20,0),
  business_profile_id NUMERIC(20,0),
  name                VARCHAR(255) NOT NULL,
  category_name       VARCHAR(100),
  categories          TEXT[],
  is_main             BOOLEAN      DEFAULT FALSE,
  rating              NUMERIC(3,1),
  reviews_count       INTEGER      DEFAULT 0,
  lat                 NUMERIC(10,7),
  lng                 NUMERIC(10,7),
  address             TEXT,
  street              TEXT,
  neighborhood        VARCHAR(150),
  city                VARCHAR(100),
  state               VARCHAR(100),
  postal_code         VARCHAR(20),
  country_code        VARCHAR(10),
  image_url           TEXT,
  gmaps_url           TEXT,
  permanently_closed  BOOLEAN      DEFAULT FALSE,
  temporarily_closed  BOOLEAN      DEFAULT FALSE,
  source              VARCHAR(30)  DEFAULT 'apify',
  created_at          TIMESTAMPTZ  DEFAULT NOW(),
  updated_at          TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS staging.reviews_cleaned (
  id                     BIGSERIAL    PRIMARY KEY,
  raw_id              BIGINT       REFERENCES raw.raw_apify_reviews(id) ON DELETE SET NULL,
  business_id            INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  external_review_id     VARCHAR(150) UNIQUE NOT NULL,
  reviewer_anon_id       VARCHAR(64),
  is_local_guide         BOOLEAN      DEFAULT FALSE,
  reviewer_total_reviews INTEGER      DEFAULT 0,
  stars                  SMALLINT     CHECK (stars BETWEEN 1 AND 5),
  likes_count            INTEGER      DEFAULT 0,
  rating_makanan         NUMERIC(2,1),
  rating_layanan         NUMERIC(2,1),
  rating_suasana         NUMERIC(2,1),
  original_text          TEXT,
  translated_text        TEXT,
  clean_text             TEXT,
  has_text               BOOLEAN      GENERATED ALWAYS AS (
                           clean_text IS NOT NULL AND length(trim(clean_text)) > 0
                         ) STORED,
  language               VARCHAR(20),
  original_language      VARCHAR(20),
  review_context         JSONB        DEFAULT '{}'::jsonb,
  review_image_urls      TEXT[],
  owner_response_text    TEXT,
  review_url             TEXT,
  published_at           TIMESTAMPTZ,
  review_date            DATE,
  cleaning_status        VARCHAR(20)  NOT NULL DEFAULT 'cleaned'
                           CHECK (cleaning_status IN ('cleaned', 'no_text', 'rejected')),
  cleaned_at             TIMESTAMPTZ  DEFAULT NOW(),
  created_at             TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_staging_biz_is_main     ON staging.businesses(is_main);
CREATE INDEX IF NOT EXISTS idx_staging_rev_business_id ON staging.reviews_cleaned(business_id);
CREATE INDEX IF NOT EXISTS idx_staging_rev_date        ON staging.reviews_cleaned(review_date);
CREATE INDEX IF NOT EXISTS idx_staging_rev_status      ON staging.reviews_cleaned(cleaning_status);
CREATE INDEX IF NOT EXISTS idx_staging_rev_stars       ON staging.reviews_cleaned(stars);
CREATE INDEX IF NOT EXISTS idx_staging_rev_has_text    ON staging.reviews_cleaned(business_id, has_text);

-- ============================================================
-- 4. ANALYTICS LAYER (Output predict.py, AI Summary & Ekspansi Lokasi)
-- ============================================================
CREATE TABLE IF NOT EXISTS analytics.review_absa_runs (
  id                BIGSERIAL    PRIMARY KEY,
  staging_review_id  BIGINT       NOT NULL REFERENCES staging.reviews_cleaned(id) ON DELETE CASCADE,
  business_id       INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  model_version     VARCHAR(50)  NOT NULL DEFAULT 'v1.0',
  min_confidence    NUMERIC(4,3),
  is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
  preprocessed_text TEXT,
  processed_at      TIMESTAMPTZ  DEFAULT NOW(),
  CONSTRAINT uq_analytics_absa_run UNIQUE (staging_review_id, model_version)
);

CREATE TABLE IF NOT EXISTS analytics.review_aspect_sentiments (
  id               BIGSERIAL    PRIMARY KEY,
  absa_run_id      BIGINT       NOT NULL REFERENCES analytics.review_absa_runs(id) ON DELETE CASCADE,
  staging_review_id BIGINT       NOT NULL REFERENCES staging.reviews_cleaned(id) ON DELETE CASCADE,
  business_id      INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  aspect           VARCHAR(20)  NOT NULL CHECK (aspect IN ('rasa', 'harga', 'pelayanan', 'tempat')),
  label            VARCHAR(20)  NOT NULL CHECK (label IN ('positive', 'negative', 'not_mentioned', 'uncertain')),
  is_mentioned     BOOLEAN      GENERATED ALWAYS AS (label <> 'not_mentioned') STORED,
  sentiment        VARCHAR(20)  GENERATED ALWAYS AS (
                     CASE WHEN label IN ('positive', 'negative') THEN label ELSE NULL END
                   ) STORED,
  confidence       NUMERIC(6,4) NOT NULL,
  class_scores     JSONB        NOT NULL DEFAULT '{}'::jsonb,
  CONSTRAINT uq_analytics_review_aspect UNIQUE (absa_run_id, aspect)
);

CREATE TABLE IF NOT EXISTS analytics.competitor_ai_summaries (
  id                SERIAL       PRIMARY KEY,
  business_id       INTEGER      NOT NULL REFERENCES staging.businesses(id) ON DELETE CASCADE,
  sample_size       INTEGER      NOT NULL DEFAULT 0,
  pros              JSONB        NOT NULL DEFAULT '[]'::jsonb,
  cons              JSONB        NOT NULL DEFAULT '[]'::jsonb,
  dominant_keywords JSONB        NOT NULL DEFAULT '[]'::jsonb,
  summary_text      TEXT,
  model_name        VARCHAR(80),
  generated_at      TIMESTAMPTZ  DEFAULT NOW(),
  expires_at        TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS analytics.expansion_candidates (
  id         SERIAL        PRIMARY KEY,
  user_id    VARCHAR(50)   REFERENCES public.users(id) ON DELETE SET NULL,
  label      VARCHAR(255)  NOT NULL,
  place_id   VARCHAR(150),
  lat        NUMERIC(10,7) NOT NULL,
  lng        NUMERIC(10,7) NOT NULL,
  status     VARCHAR(30)   DEFAULT 'saved' CHECK (status IN ('saved', 'analyzed', 'archived')),
  created_at TIMESTAMPTZ   DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS analytics.expansion_analyses (
  id                    SERIAL       PRIMARY KEY,
  candidate_id          INTEGER      NOT NULL REFERENCES analytics.expansion_candidates(id) ON DELETE CASCADE,
  radius_m              INTEGER      NOT NULL DEFAULT 1000,
  total_score           SMALLINT     NOT NULL CHECK (total_score BETWEEN 0 AND 100),
  score_label           VARCHAR(50)  NOT NULL,
  breakdown             JSONB        NOT NULL DEFAULT '[]'::jsonb,
  aspect_gap            JSONB        NOT NULL DEFAULT '[]'::jsonb,
  competitor_count      INTEGER      NOT NULL DEFAULT 0,
  avg_competitor_rating NUMERIC(3,2),
  nearest_competitor_m  INTEGER,
  nearby_competitors    JSONB        DEFAULT '[]'::jsonb,
  ai_recommendation     JSONB,
  analyzed_at           TIMESTAMPTZ  DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS analytics.pipeline_runs (
  id              BIGSERIAL    PRIMARY KEY,
  pipeline_name   VARCHAR(80)  NOT NULL,
  model_version   VARCHAR(50),
  total_reviews   INTEGER,
  absa_reviews    INTEGER,
  quality_summary JSONB        DEFAULT '{}'::jsonb,
  status          VARCHAR(20)  NOT NULL DEFAULT 'success' CHECK (status IN ('success', 'failed')),
  finished_at     TIMESTAMPTZ  DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analytics_absa_active         ON analytics.review_absa_runs(business_id) WHERE is_active = TRUE;
CREATE UNIQUE INDEX IF NOT EXISTS uq_analytics_absa_one_active ON analytics.review_absa_runs(staging_review_id) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_analytics_asp_aspect          ON analytics.review_aspect_sentiments(aspect, label);
CREATE INDEX IF NOT EXISTS idx_analytics_asp_review          ON analytics.review_aspect_sentiments(staging_review_id);
CREATE INDEX IF NOT EXISTS idx_analytics_asp_business        ON analytics.review_aspect_sentiments(business_id, aspect);
CREATE INDEX IF NOT EXISTS idx_analytics_comp_sum_biz        ON analytics.competitor_ai_summaries(business_id, generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_analytics_exp_analyses_cand   ON analytics.expansion_analyses(candidate_id, analyzed_at DESC);

-- ============================================================
-- 5. MATERIALIZED VIEWS & ANALYTICAL VIEWS (schema: analytics)
-- ============================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_business_summary AS
SELECT
  b.id AS business_id,
  b.place_id,
  b.name AS business_title,
  b.is_main,
  CASE WHEN b.is_main THEN 'main' ELSE 'competitor' END AS business_role,
  b.rating,
  b.lat,
  b.lng,
  b.address,
  COUNT(r.id)::int AS total_reviews,
  COUNT(r.id) FILTER (WHERE r.has_text)::int AS reviews_with_text,
  COUNT(r.id) FILTER (WHERE NOT r.has_text)::int AS reviews_without_text,
  ROUND((COUNT(r.id) FILTER (WHERE r.has_text)::numeric / NULLIF(COUNT(r.id), 0)) * 100, 2) AS text_coverage_percent,
  COUNT(ar.id)::int AS reviews_with_absa,
  ROUND(AVG(r.stars), 4) AS average_stars,
  COUNT(r.id) FILTER (WHERE r.stars = 5)::int AS star_5_count,
  COUNT(r.id) FILTER (WHERE r.stars = 4)::int AS star_4_count,
  COUNT(r.id) FILTER (WHERE r.stars = 3)::int AS star_3_count,
  COUNT(r.id) FILTER (WHERE r.stars = 2)::int AS star_2_count,
  COUNT(r.id) FILTER (WHERE r.stars = 1)::int AS star_1_count,
  ROUND((COUNT(r.id) FILTER (WHERE r.stars >= 4)::numeric / NULLIF(COUNT(r.stars), 0)) * 100, 1) AS positive_star_percentage,
  MIN(r.review_date) AS earliest_review,
  MAX(r.review_date) AS latest_review,
  COUNT(DISTINCT EXTRACT(YEAR FROM r.review_date))::int AS active_review_years
FROM staging.businesses b
LEFT JOIN staging.reviews_cleaned r ON r.business_id = b.id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
GROUP BY b.id;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_biz_summary_id ON analytics.mv_business_summary(business_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_daily_aggregation AS
SELECT
  b.id AS business_id,
  b.name AS business_title,
  b.is_main,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  EXTRACT(MONTH FROM r.review_date)::int AS review_month,
  EXTRACT(DAY FROM r.review_date)::int AS review_day,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  r.review_date AS review_date_key,
  COUNT(r.id)::int AS total_reviews,
  COUNT(r.id) FILTER (WHERE r.has_text)::int AS reviews_with_text,
  COUNT(r.id) FILTER (WHERE NOT r.has_text)::int AS reviews_without_text,
  COUNT(ar.id)::int AS reviews_with_absa,
  SUM(r.stars)::bigint AS stars_sum,
  COUNT(r.stars)::int AS stars_count,
  ROUND(AVG(r.stars), 4) AS average_stars
FROM staging.reviews_cleaned r
JOIN staging.businesses b ON b.id = r.business_id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE
WHERE r.review_date IS NOT NULL
GROUP BY b.id, b.name, b.is_main, r.review_date;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_daily_agg_pk ON analytics.mv_daily_aggregation(business_id, review_date_key);

CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_daily_sentiment AS
SELECT
  ar.business_id,
  r.review_date AS period,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  asp.aspect,
  COUNT(DISTINCT ar.staging_review_id)::int AS total_absa_reviews,
  COUNT(*) FILTER (WHERE asp.is_mentioned)::int AS mentioned_reviews,
  COUNT(*) FILTER (WHERE NOT asp.is_mentioned)::int AS not_mentioned_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'positive')::int AS positive_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'negative')::int AS negative_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'uncertain')::int AS unclassified_reviews,
  AVG(asp.confidence) AS average_confidence
FROM analytics.review_absa_runs ar
JOIN staging.reviews_cleaned r ON r.id = ar.staging_review_id
JOIN analytics.review_aspect_sentiments asp ON asp.absa_run_id = ar.id
WHERE ar.is_active = TRUE AND r.review_date IS NOT NULL
GROUP BY ar.business_id, r.review_date, asp.aspect;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_daily_sent_pk ON analytics.mv_daily_sentiment(business_id, period, aspect);

CREATE OR REPLACE VIEW analytics.v_monthly_aggregation AS
SELECT
  business_id,
  business_title,
  is_main,
  review_year,
  review_month,
  year_month,
  SUM(total_reviews)::int AS total_reviews,
  SUM(reviews_with_text)::int AS reviews_with_text,
  SUM(reviews_without_text)::int AS reviews_without_text,
  SUM(reviews_with_absa)::int AS reviews_with_absa,
  ROUND(SUM(stars_sum)::numeric / NULLIF(SUM(stars_count), 0), 4) AS average_stars
FROM analytics.mv_daily_aggregation
GROUP BY business_id, business_title, is_main, review_year, review_month, year_month;

CREATE OR REPLACE VIEW analytics.v_yearly_aggregation AS
SELECT
  business_id,
  business_title,
  CASE WHEN is_main THEN 'main' ELSE 'competitor' END AS business_role,
  review_year,
  SUM(total_reviews)::int AS total_reviews,
  SUM(reviews_with_text)::int AS reviews_with_text,
  SUM(reviews_without_text)::int AS reviews_without_text,
  SUM(reviews_with_absa)::int AS reviews_with_absa,
  ROUND(SUM(stars_sum)::numeric / NULLIF(SUM(stars_count), 0), 4) AS average_stars
FROM analytics.mv_daily_aggregation
GROUP BY business_id, business_title, is_main, review_year;

CREATE OR REPLACE VIEW analytics.v_aspect_summary AS
SELECT
  asp.aspect,
  COUNT(*)::int AS total_reviews,
  COUNT(*) FILTER (WHERE asp.is_mentioned)::int AS mentioned_reviews,
  COUNT(*) FILTER (WHERE NOT asp.is_mentioned)::int AS not_mentioned_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'positive')::int AS positive_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'negative')::int AS negative_reviews,
  COUNT(*) FILTER (WHERE asp.label = 'uncertain')::int AS unclassified_reviews,
  AVG(asp.confidence) AS average_confidence
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.businesses b ON b.id = asp.business_id AND b.is_main = TRUE
GROUP BY asp.aspect;

CREATE OR REPLACE VIEW analytics.v_yearly_sentiment AS
SELECT
  ds.review_year,
  ds.aspect,
  SUM(ds.mentioned_reviews)::int AS mentioned_reviews,
  SUM(ds.positive_reviews)::int AS positive_reviews,
  SUM(ds.negative_reviews)::int AS negative_reviews,
  SUM(ds.unclassified_reviews)::int AS unclassified_reviews
FROM analytics.mv_daily_sentiment ds
JOIN staging.businesses b ON b.id = ds.business_id AND b.is_main = TRUE
GROUP BY ds.review_year, ds.aspect;

CREATE OR REPLACE VIEW analytics.v_monthly_sentiment AS
SELECT
  ds.year_month,
  ds.aspect,
  SUM(ds.mentioned_reviews)::int AS mentioned_reviews,
  SUM(ds.positive_reviews)::int AS positive_reviews,
  SUM(ds.negative_reviews)::int AS negative_reviews,
  SUM(ds.unclassified_reviews)::int AS unclassified_reviews
FROM analytics.mv_daily_sentiment ds
JOIN staging.businesses b ON b.id = ds.business_id AND b.is_main = TRUE
GROUP BY ds.year_month, ds.aspect;

CREATE OR REPLACE VIEW analytics.v_classification_status AS
SELECT
  asp.aspect,
  asp.label AS classification_status,
  COUNT(*)::int AS review_count
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.businesses b ON b.id = asp.business_id AND b.is_main = TRUE
WHERE asp.is_mentioned = TRUE
GROUP BY asp.aspect, asp.label;

CREATE OR REPLACE VIEW analytics.v_absa_long AS
SELECT
  r.external_review_id AS "reviewId",
  r.review_date AS date,
  to_char(r.review_date, 'YYYY-MM-DD') AS date_key,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  r.stars,
  COALESCE(r.clean_text, r.original_text, '') AS review_text_clean,
  asp.aspect,
  CASE asp.label
    WHEN 'not_mentioned' THEN 'Tidak dibahas'
    WHEN 'positive'      THEN 'Positif'
    WHEN 'negative'      THEN 'Negatif'
    ELSE 'Belum terklasifikasi'
  END AS result,
  asp.confidence,
  asp.label AS status
FROM analytics.review_aspect_sentiments asp
JOIN analytics.review_absa_runs ar ON ar.id = asp.absa_run_id AND ar.is_active = TRUE
JOIN staging.reviews_cleaned r ON r.id = asp.staging_review_id
JOIN staging.businesses b ON b.id = r.business_id AND b.is_main = TRUE;

CREATE OR REPLACE VIEW analytics.v_historical_reviews AS
SELECT
  b.place_id AS "placeId",
  r.external_review_id AS "reviewId",
  b.name AS business_title,
  b.is_main,
  COALESCE(r.clean_text, r.original_text) AS review_text,
  COALESCE(r.clean_text, r.original_text, '') AS review_text_clean,
  r.review_date AS date,
  to_char(r.review_date, 'YYYY-MM-DD') AS date_key,
  to_char(r.review_date, 'YYYY-MM') AS year_month,
  EXTRACT(YEAR FROM r.review_date)::int AS review_year,
  EXTRACT(MONTH FROM r.review_date)::int AS review_month,
  EXTRACT(DAY FROM r.review_date)::int AS review_day,
  r.stars,
  r.has_text,
  (ar.id IS NOT NULL) AS has_absa
FROM staging.reviews_cleaned r
JOIN staging.businesses b ON b.id = r.business_id
LEFT JOIN analytics.review_absa_runs ar ON ar.staging_review_id = r.id AND ar.is_active = TRUE;

-- ============================================================
-- 6. COMPATIBILITY VIEWS UNTUK BACKEND EXPRESS (schema: public)
--    Dibuat hanya jika tabel fisik lama public.businesses / public.reviews belum ada
-- ============================================================
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_tables WHERE schemaname = 'public' AND tablename = 'businesses'
  ) THEN
    EXECUTE '
      CREATE OR REPLACE VIEW public.businesses AS
      SELECT id, name, is_main, rating, lat, lng, address, created_at
      FROM staging.businesses;
    ';
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_tables WHERE schemaname = 'public' AND tablename = 'reviews'
  ) THEN
    EXECUTE '
      CREATE OR REPLACE VIEW public.reviews AS
      SELECT
        r.id,
        r.business_id,
        COALESCE(r.clean_text, r.original_text, '''') AS review_text,
        r.reviewer_anon_id AS reviewer,
        r.review_date,
        r.stars,
        CASE
          WHEN b.is_main = FALSE THEN NULL
          WHEN COUNT(*) FILTER (WHERE asp.sentiment = ''positive'') > 0
           AND COUNT(*) FILTER (WHERE asp.sentiment = ''negative'') = 0 THEN ''positive''
          WHEN COUNT(*) FILTER (WHERE asp.sentiment = ''negative'') > 0
           AND COUNT(*) FILTER (WHERE asp.sentiment = ''positive'') = 0 THEN ''negative''
          ELSE NULL
        END AS sentiment,
        MAX(asp.sentiment) FILTER (WHERE asp.aspect = ''rasa'')      AS aspect_rasa,
        MAX(asp.sentiment) FILTER (WHERE asp.aspect = ''harga'')     AS aspect_harga,
        MAX(asp.sentiment) FILTER (WHERE asp.aspect = ''pelayanan'') AS aspect_pelayanan,
        MAX(asp.sentiment) FILTER (WHERE asp.aspect = ''tempat'')    AS aspect_tempat,
        r.created_at
      FROM staging.reviews_cleaned r
      JOIN staging.businesses b ON b.id = r.business_id
      LEFT JOIN analytics.review_absa_runs ar
        ON ar.staging_review_id = r.id AND ar.is_active = TRUE
      LEFT JOIN analytics.review_aspect_sentiments asp
        ON asp.absa_run_id = ar.id
      WHERE r.has_text = TRUE
      GROUP BY r.id, b.is_main;
    ';
  END IF;
END $$;
