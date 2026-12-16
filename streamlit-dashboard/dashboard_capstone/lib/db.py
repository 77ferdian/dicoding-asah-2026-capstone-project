"""Akses data dashboard dari PostgreSQL (analytics schema).

Menyediakan fungsi-fungsi untuk memuat tabel-tabel yang dibutuhkan
`lib/data.load_package()` tanpa bergantung pada file CSV paket.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator

import pandas as pd
import psycopg

from .data import (
    ASPECTS,
    ASPECT_LABEL,
    BUSINESS_SHORT,
    MAIN_BUSINESS,
    MONTH_LONG,
    MONTH_SHORT,
    RESULT_ORDER,
)

# --------------------------------------------------------------------------- koneksi
def _dsn() -> str:
    """Bangun DSN dari env vars yang sama dipakai compose."""
    return " ".join(
        f"{k}={v}"
        for k, v in [
            ("host", os.getenv("PGHOST", "postgres")),
            ("port", os.getenv("PGPORT", "5432")),
            ("dbname", os.getenv("PGDATABASE", "lintang_bakso_db")),
            ("user", os.getenv("PGUSER", "lintang_admin")),
            ("password", os.getenv("PGPASSWORD", "your_secure_password")),
            ("connect_timeout", "10"),
        ]
    )


@contextmanager
def _conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(_dsn(), row_factory=psycopg.rows.dict_row) as conn:
        yield conn


# --------------------------------------------------------------------------- helper
def _q(sql: str, **params) -> pd.DataFrame:
    with _conn() as c:
        with c.cursor() as cur:
            cur.execute(sql, params or None)
            rows = cur.fetchall()
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- loaders
def _load_historical_reviews() -> pd.DataFrame:
    sql = """
        SELECT
            "placeId" AS place_id,
            "reviewId",
            business_title,
            "is_main",
            review_text,
            review_text_clean,
            date,
            date_key,
            year_month,
            review_year,
            review_month,
            review_day,
            stars,
            has_text,
            has_absa
        FROM analytics.v_historical_reviews
    """
    return _q(sql)


def _load_absa_long() -> pd.DataFrame:
    # v_absa_long sudah berbentuk panjang dengan kolom result = "Positif"/"Negatif"/"Tidak dibahas"/"Belum terklasifikasi"
    return _q("SELECT * FROM analytics.v_absa_long")


def _load_aggregations() -> Dict[str, pd.DataFrame]:
    """Muat semua tabel agregasi dalam sekali."""
    return {
        "aspect_summary": _q("SELECT * FROM analytics.v_aspect_summary"),
        "business_summary": _q("SELECT * FROM analytics.mv_business_summary"),
        "business_comparison": _q("SELECT * FROM analytics.mv_business_summary"),
        "classification_status": _q("SELECT * FROM analytics.v_classification_status"),
        "daily_aggregation": _q("SELECT * FROM analytics.mv_daily_aggregation"),
        "daily_sentiment": _q("SELECT * FROM analytics.mv_daily_sentiment"),
        "monthly_aggregation": _q("SELECT * FROM analytics.v_monthly_aggregation"),
        "monthly_sentiment": _q("SELECT * FROM analytics.v_monthly_sentiment"),
        "yearly_aggregation": _q("SELECT * FROM analytics.v_yearly_aggregation"),
        "yearly_sentiment": _q("SELECT * FROM analytics.v_yearly_sentiment"),
    }


def load_package_from_db() -> Dict[str, Any]:
    """Mirip `load_package()` tapi ambil data dari PostgreSQL."""
    import json

    # 1. Paket agregasi
    tables = _load_aggregations()

    # 2. Rename kolom agar cocok expect `lib/data`
    # aspect_summary: average_confidence -> average_teacher_confidence
    if "aspect_summary" in tables:
        tables["aspect_summary"] = tables["aspect_summary"].rename(
            columns={"average_confidence": "average_teacher_confidence"}
        )

    # daily_sentiment: tambah period_level = 'day'
    if "daily_sentiment" in tables:
        tables["daily_sentiment"]["period_level"] = "day"

    # business_comparison: ambil kolom subset + rename business_role -> business_role
    # sudah ada di mv_business_summary

    # yearly_comparison: subset dari yearly_aggregation
    tables["yearly_comparison"] = tables["yearly_aggregation"][
        ["business_title", "review_year", "total_reviews", "reviews_with_text", "average_stars", "business_role"]
    ].copy()

    # 3. Reviews + absa_long
    reviews = _load_historical_reviews()
    absa_long = _load_absa_long()

    # _prep_reviews untuk review_text_clean dsb
    from .data import _prep_reviews
    reviews = _prep_reviews(reviews)

    # 4. Gabung reviews + absa_long untuk build absa_long lokal
    # (lib/data.build_absa_long butuh absa_mentioned_* columns; tapi absa_long dari DB sudah jadi)
    # Kita provide absa_long dari DB, plus reviews untuk drill-down.

    # 5. Dokumentasi statis (tetap dari file — kecil)
    pkg_dir = Path(__file__).resolve().parent.parent / "package"
    doc, audit = pkg_dir / "documentation", pkg_dir / "audit"

    out = dict(tables)
    out["reviews"] = reviews
    out["absa_long"] = absa_long
    out["metric_definitions"] = pd.read_csv(doc / "dashboard_metric_definitions.csv", encoding="utf-8-sig")
    out["data_dictionary"] = pd.read_csv(doc / "data_dictionary.csv", encoding="utf-8-sig")
    out["dataset_inventory"] = pd.read_csv(doc / "dataset_inventory.csv", encoding="utf-8-sig")
    out["quality_audit"] = pd.read_csv(audit / "dashboard_quality_audit.csv", encoding="utf-8-sig")

    with open(audit / "dashboard_quality_summary.json", encoding="utf-8") as fh:
        out["quality_summary"] = json.load(fh)
    with open(pkg_dir / "manifest.json", encoding="utf-8") as fh:
        out["manifest"] = json.load(fh)

    # bounds
    main = reviews[reviews["business_title"] == MAIN_BUSINESS]
    out["bounds"] = {
        "first_year": int(main["review_year"].min()),
        "last_year": int(main["review_year"].max()),
        "last_date": main["date"].max().normalize(),
    }
    return out


# --------------------------------------------------------------------------- health check
def ping_db() -> bool:
    try:
        with _conn() as c:
            c.execute("SELECT 1")
        return True
    except Exception:
        return False
