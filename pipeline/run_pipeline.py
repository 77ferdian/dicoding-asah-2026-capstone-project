"""CLI orchestrator pipeline Medallion (Bronze -> Silver -> Gold)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline.bronze import ingest_apify, ingest_csv
from pipeline.config import (
    BATCH_SIZE,
    MAIN_PLACE_ID,
    MIN_CONFIDENCE,
    MODEL_VERSION,
    get_default_csv_paths,
)
from pipeline.db import get_connection, run_migration
from pipeline.gold import run_absa
from pipeline.refresh import refresh_gold_views
from pipeline.silver import clean_reviews, upsert_businesses


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ETL Pipeline Medallion (Bronze -> Silver -> Gold) Lintang Bakso"
    )
    parser.add_argument(
        "--source",
        choices=("csv", "apify"),
        help="Sumber data untuk stage Bronze (wajib jika stage=bronze atau stage=all)",
    )
    parser.add_argument(
        "--stage",
        choices=("all", "bronze", "silver", "gold", "refresh"),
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

    if args.stage in ("all", "bronze") and not args.source:
        parser.error("--source (csv|apify) wajib diisi saat --stage adalah all atau bronze")

    result: dict[str, object] = {"stage": args.stage}
    with get_connection() as conn:
        if args.migrate:
            run_migration(conn)
            result["migrated"] = True

        if args.stage in ("all", "bronze"):
            if args.source == "csv":
                paths = args.csv_paths or get_default_csv_paths()
                result["bronze"] = ingest_csv(conn, paths)
            else:
                result["bronze"] = ingest_apify(
                    conn, limit=args.limit, start_date=args.start_date
                )

        if args.stage in ("all", "silver"):
            biz_map = upsert_businesses(conn, main_place_id=MAIN_PLACE_ID)
            cleaned_count = clean_reviews(conn, business_map=biz_map)
            result["silver"] = {
                "businesses": len(biz_map),
                "reviews_inserted": cleaned_count,
            }

        if args.stage in ("all", "gold"):
            absa_count = run_absa(
                conn,
                min_confidence=args.min_confidence,
                model_version=args.model_version,
            )
            result["gold"] = {"absa_processed": absa_count}
            if args.with_competitor_summary:
                result["gold_competitor_summary"] = "skipped (not implemented yet)"

        if args.stage in ("all", "gold", "refresh"):
            refresh_gold_views(conn, model_version=args.model_version)
            result["refreshed"] = True

    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
