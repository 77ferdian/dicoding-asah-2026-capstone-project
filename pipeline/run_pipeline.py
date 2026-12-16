"""CLI orchestrator pipeline Medallion (Raw -> Staging -> Analytics)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline.raw import ingest_apify, ingest_csv
from pipeline.config import (
    BATCH_SIZE,
    MAIN_PLACE_ID,
    MIN_CONFIDENCE,
    MODEL_VERSION,
    get_default_csv_paths,
)
from pipeline.db import get_connection, run_migration
from pipeline.analytics import run_absa
from pipeline.refresh import refresh_analytics_views
from pipeline.staging import clean_reviews, upsert_businesses


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ETL Pipeline Medallion (Raw -> Staging -> Analytics) Lintang Bakso"
    )
    parser.add_argument(
        "--source",
        choices=("csv", "apify"),
        help="Sumber data untuk stage Raw (wajib jika stage=raw atau stage=all)",
    )
    parser.add_argument(
        "--stage",
        choices=("all", "raw", "staging", "analytics", "refresh"),
        default="all",
        help="Tahap pipeline yang dijalankan (default: all)",
    )
    parser.add_argument(
        "--csv-paths",
        nargs="+",
        type=Path,
        help="Daftar path CSV Apify (default: 7 file CSV di APIFY_CSV_DIR)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=BATCH_SIZE,
        help=f"Maksimum review untuk batch Apify (default: {BATCH_SIZE})",
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help="Override reviewsStartDate YYYY-MM-DD untuk Apify",
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=MIN_CONFIDENCE,
        help=f"Ambang confidence ABSA (default: {MIN_CONFIDENCE})",
    )
    parser.add_argument(
        "--model-version",
        type=str,
        default=MODEL_VERSION,
        help=f"Versi model ABSA (default: {MODEL_VERSION})",
    )
    parser.add_argument(
        "--migrate",
        action="store_true",
        help="Jalankan migrasi DDL 002_medallion_schema.sql sebelum pipeline",
    )
    parser.add_argument(
        "--with-competitor-summary",
        action="store_true",
        help="Placeholder untuk ringkasan AI kompetitor (belum diaktifkan)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.stage in ("all", "raw") and not args.source:
        parser.error("--source (csv|apify) wajib diisi saat --stage adalah all atau raw")

    result: dict[str, object] = {"stage": args.stage}
    with get_connection() as conn:
        if args.migrate:
            run_migration(conn)
            result["migrated"] = True

        if args.stage in ("all", "raw"):
            if args.source == "csv":
                paths = args.csv_paths or get_default_csv_paths()
                result["raw"] = ingest_csv(conn, paths)
            else:
                result["raw"] = ingest_apify(
                    conn, limit=args.limit, start_date=args.start_date
                )

        if args.stage in ("all", "staging"):
            biz_map = upsert_businesses(conn, main_place_id=MAIN_PLACE_ID)
            cleaned_count = clean_reviews(conn, business_map=biz_map)
            result["staging"] = {
                "businesses": len(biz_map),
                "reviews_inserted": cleaned_count,
            }

        if args.stage in ("all", "analytics"):
            absa_count = run_absa(
                conn,
                min_confidence=args.min_confidence,
                model_version=args.model_version,
            )
            result["analytics"] = {"absa_processed": absa_count}
            if args.with_competitor_summary:
                result["gold_competitor_summary"] = "skipped (not implemented yet)"

        if args.stage in ("all", "analytics", "refresh"):
            refresh_analytics_views(conn, model_version=args.model_version)
            result["refreshed"] = True

    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
