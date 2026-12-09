"""Akses data ulasan: database PostgreSQL (belum) + dummy CSV dari `datasets/`.

Selama skema database belum siap, fungsi `load_dummy_reviews` memuat ulasan
dari CSV hasil scraping. Format kolom: `reviewId,place_name,date,rating,review,
rasa,tempat,harga,pelayanan`. Label aspek `positif`/`negatif` dinormalisasi oleh
`generative.insight`.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = BASE_DIR / "datasets"

LINTANG_CSV = "bakso_lintang_reviews_with_sentiment.csv"
KOMPETITOR_CSV = "bakso_reviews_with_sentiment.csv"

# nama bisnis utama
MAIN_BUSINESS_NAMES = {"lintang bakso", "bakso lintang"}


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def _normalize_row(row: dict) -> dict:
    name = (row.get("place_name") or row.get("business_name") or "").strip()
    return {
        "review_id": row.get("reviewId") or row.get("review_id"),
        "business_name": name,
        "place_name": name,
        "date": row.get("date") or row.get("review_date") or row.get("created_at"),
        "rating": row.get("rating"),
        "review": row.get("review") or row.get("review_text"),
        "rasa": row.get("rasa"),
        "tempat": row.get("tempat"),
        "harga": row.get("harga"),
        "pelayanan": row.get("pelayanan"),
    }


def load_dummy_reviews(
    source: str = "lintang", datasets_dir: Path | None = None
) -> list[dict]:
    """Muat ulasan dummy dari CSV.

    source: `lintang` (hanya Lintang Bakso), `kompetitor`, atau `all`.
    """
    base = Path(datasets_dir) if datasets_dir else DATASETS_DIR
    if source == "lintang":
        paths = [base / LINTANG_CSV]
    elif source == "kompetitor":
        paths = [base / KOMPETITOR_CSV]
    elif source == "all":
        paths = [base / LINTANG_CSV, base / KOMPETITOR_CSV]
    else:
        raise ValueError(f"source dummy tidak dikenal: {source}")
    rows: list[dict] = []
    for path in paths:
        rows.extend(_normalize_row(row) for row in _read_csv(path))
    return rows


def filter_lintang(reviews: Iterable[dict]) -> list[dict]:
    """Filter ulasan untuk Lintang Bakso saja (isolasi bisnis)."""
    return [
        r
        for r in reviews
        if str(r.get("business_name") or r.get("place_name") or "").strip().lower()
        in MAIN_BUSINESS_NAMES
    ]


def filter_kompetitor(reviews: Iterable[dict]) -> list[dict]:
    """Filter ulasan kompetitor (bukan Lintang Bakso)."""
    return [
        r
        for r in reviews
        if str(r.get("business_name") or r.get("place_name") or "").strip().lower()
        not in MAIN_BUSINESS_NAMES
    ]
