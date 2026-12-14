"""Refresh Materialized Views Gold dan catat log ke gold.pipeline_runs."""

from __future__ import annotations

import psycopg

from pipeline.config import MODEL_VERSION

MATERIALIZED_VIEWS: tuple[str, ...] = (
    "gold.mv_business_summary",
    "gold.mv_daily_aggregation",
    "gold.mv_daily_sentiment",
)


def refresh_gold_views(
    conn: psycopg.Connection,
    model_version: str = MODEL_VERSION,
    pipeline_name: str = "medallion_absa_refresh",
) -> None:
    """Refresh seluruh materialized view Gold dan catat audit pipeline_runs."""
    with conn.cursor() as cur:
        for view in MATERIALIZED_VIEWS:
            cur.execute(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view}")
        cur.execute(
            """
            INSERT INTO gold.pipeline_runs (
              pipeline_name, model_version, total_reviews, absa_reviews, status
            )
            SELECT
              %s,
              %s,
              (SELECT COUNT(*) FROM silver.reviews_cleaned),
              (SELECT COUNT(*) FROM gold.review_absa_runs WHERE is_active = TRUE),
              'success'
            """,
            (pipeline_name, model_version),
        )
    conn.commit()
