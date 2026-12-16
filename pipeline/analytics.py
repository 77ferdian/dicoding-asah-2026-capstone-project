"""Analytics layer enrichment: inferensi ABSA (ModelRegistry) untuk bisnis utama."""

from __future__ import annotations

import json
import sys
from typing import Any

import psycopg

from pipeline.config import GEN_AI_DIR, MIN_CONFIDENCE, MODEL_VERSION

if str(GEN_AI_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_AI_DIR))

from src.predict import ASPECTS, ModelRegistry  # noqa: E402


def run_absa(
    conn: psycopg.Connection,
    min_confidence: float = MIN_CONFIDENCE,
    model_version: str = MODEL_VERSION,
    batch_size: int = 200,
    registry: Any | None = None,
) -> int:
    """Jalankan inferensi ABSA untuk ulasan bisnis utama yang belum diproses."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT r.id, r.business_id, r.clean_text
              FROM staging.reviews_cleaned r
              JOIN staging.businesses b ON b.id = r.business_id
             WHERE b.is_main = TRUE
               AND r.cleaning_status = 'cleaned'
               AND r.has_text = TRUE
               AND NOT EXISTS (
                 SELECT 1
                   FROM analytics.review_absa_runs ar
                  WHERE ar.staging_review_id = r.id
                    AND ar.model_version = %s
               )
             ORDER BY r.id ASC
            """,
            (model_version,),
        )
        pending = cur.fetchall()

    if not pending:
        return 0

    model_reg = registry or ModelRegistry()
    processed = 0

    for idx in range(0, len(pending), batch_size):
        chunk = pending[idx : idx + batch_size]
        texts = [row[2] for row in chunk]
        predictions = model_reg.analyze_many(texts, min_confidence=min_confidence)

        with conn.cursor() as cur:
            for (silver_id, business_id, _), pred in zip(chunk, predictions):
                cur.execute(
                    """
                    UPDATE analytics.review_absa_runs
                       SET is_active = FALSE
                     WHERE staging_review_id = %s
                       AND is_active = TRUE
                    """,
                    (silver_id,),
                )
                cur.execute(
                    """
                    INSERT INTO analytics.review_absa_runs (
                      staging_review_id, business_id, model_version,
                      min_confidence, is_active, preprocessed_text
                    )
                    VALUES (%s, %s, %s, %s, TRUE, %s)
                    ON CONFLICT (staging_review_id, model_version) DO NOTHING
                    RETURNING id
                    """,
                    (
                        silver_id,
                        business_id,
                        model_version,
                        min_confidence,
                        pred.get("clean_text", ""),
                    ),
                )
                run_row = cur.fetchone()
                if not run_row:
                    continue
                absa_run_id = run_row[0]

                aspect_rows = []
                for aspect in ASPECTS:
                    asp_data = pred["aspects"][aspect]
                    aspect_rows.append(
                        (
                            absa_run_id,
                            silver_id,
                            business_id,
                            aspect,
                            asp_data["label"],
                            asp_data["confidence"],
                            json.dumps(asp_data.get("scores", {}), ensure_ascii=False),
                        )
                    )
                cur.executemany(
                    """
                    INSERT INTO analytics.review_aspect_sentiments (
                      absa_run_id, staging_review_id, business_id,
                      aspect, label, confidence, class_scores
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (absa_run_id, aspect) DO NOTHING
                    """,
                    aspect_rows,
                )
                processed += 1
        conn.commit()

    return processed
