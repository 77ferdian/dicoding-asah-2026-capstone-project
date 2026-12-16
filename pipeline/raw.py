"""Bronze layer ingestion: seed CSV Apify dan batch incremental Apify API."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import httpx
import psycopg

from pipeline.config import ACTOR_ID, APIFY_TOKEN, BATCH_SIZE, MAIN_PLACE_ID
from pipeline.pii import hash_reviewer, strip_pii


def _parse_ts(value: Any) -> datetime | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _start_ingestion_run(
    conn: psycopg.Connection,
    source: str,
    search_query: str,
    external_id: str | None = None,
) -> str:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.ingestion_runs (source, external_id, search_query, status)
            VALUES (%s, %s, %s, 'running')
            RETURNING id::text
            """,
            (source, external_id, search_query),
        )
        run_id = cur.fetchone()[0]
    conn.commit()
    return run_id


def _finish_ingestion_run(
    conn: psycopg.Connection,
    run_id: str,
    status: str,
    total_records: int = 0,
    error_message: str | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE bronze.ingestion_runs
               SET status = %s,
                   total_records = %s,
                   error_message = %s,
                   finished_at = NOW()
             WHERE id = %s::uuid
            """,
            (status, total_records, error_message, run_id),
        )
    conn.commit()


def _insert_bronze_rows(
    conn: psycopg.Connection,
    run_id: str,
    rows: Iterable[dict[str, Any]],
    chunk_size: int = 500,
) -> tuple[int, int]:
    """Strip PII, hash reviewerId, dan insert batch ke bronze.raw_apify_reviews.

    Mengembalikan (total_seen, total_inserted).
    """
    sql = """
        INSERT INTO bronze.raw_apify_reviews
          (ingestion_run_id, external_review_id, place_id, reviewer_anon_id, scraped_at, raw_payload)
        VALUES (%s::uuid, %s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (external_review_id, scraped_at) DO NOTHING
    """
    total_seen = 0
    total_inserted = 0
    batch: list[tuple[Any, ...]] = []

    def _flush(buf: list[tuple[Any, ...]]) -> int:
        if not buf:
            return 0
        with conn.cursor() as cur:
            cur.executemany(sql, buf)
            inserted = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
        conn.commit()
        return inserted

    for row in rows:
        review_id = str(row.get("reviewId") or "").strip()
        place_id = str(row.get("placeId") or "").strip()
        if not review_id or not place_id:
            continue
        total_seen += 1
        anon_id = hash_reviewer(row.get("reviewerId"))
        clean_payload = strip_pii(row)
        scraped_at = _parse_ts(row.get("scrapedAt"))
        batch.append(
            (
                run_id,
                review_id,
                place_id,
                anon_id,
                scraped_at,
                json.dumps(clean_payload, ensure_ascii=False),
            )
        )
        if len(batch) >= chunk_size:
            total_inserted += _flush(batch)
            batch.clear()

    if batch:
        total_inserted += _flush(batch)

    return total_seen, total_inserted


def ingest_csv(
    conn: psycopg.Connection, csv_paths: list[Path], chunk_size: int = 500
) -> dict[str, Any]:
    """Seed data awal dari file CSV Apify ke bronze.raw_apify_reviews."""
    if not csv_paths:
        raise ValueError("Daftar csv_paths kosong; tidak ada file CSV untuk di-ingest.")

    summary: dict[str, Any] = {"files": [], "total_seen": 0, "total_inserted": 0}
    for path in csv_paths:
        path = Path(path)
        run_id = _start_ingestion_run(conn, source="csv_import", search_query=path.name)
        try:
            with path.open(encoding="utf-8-sig", newline="") as fp:
                reader = csv.DictReader(fp)
                seen, inserted = _insert_bronze_rows(
                    conn, run_id, reader, chunk_size=chunk_size
                )
            _finish_ingestion_run(conn, run_id, status="success", total_records=seen)
            summary["files"].append(
                {
                    "file": path.name,
                    "run_id": run_id,
                    "seen": seen,
                    "inserted": inserted,
                }
            )
            summary["total_seen"] += seen
            summary["total_inserted"] += inserted
        except Exception as exc:
            conn.rollback()
            _finish_ingestion_run(
                conn, run_id, status="failed", total_records=0, error_message=str(exc)
            )
            raise
    return summary


def get_main_place_id(conn: psycopg.Connection, default: str = MAIN_PLACE_ID) -> str:
    """Ambil place_id bisnis utama dari silver.businesses, fallback ke konstanta."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT place_id FROM silver.businesses WHERE is_main = TRUE LIMIT 1"
        )
        row = cur.fetchone()
    return row[0] if row and row[0] else default


def get_latest_watermark(
    conn: psycopg.Connection, place_id: str = MAIN_PLACE_ID
) -> str | None:
    """Ambil tanggal publishedAtDate terbaru (YYYY-MM-DD) dari batch sebelumnya."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT MAX(r.review_date)
              FROM silver.reviews_cleaned r
              JOIN silver.businesses b ON b.id = r.business_id
             WHERE b.place_id = %s
            """,
            (place_id,),
        )
        row = cur.fetchone()
        if row and row[0]:
            return row[0].isoformat()

        cur.execute(
            """
            SELECT MAX((raw_payload->>'publishedAtDate')::timestamptz)::date
              FROM bronze.raw_apify_reviews
             WHERE place_id = %s
               AND raw_payload->>'publishedAtDate' IS NOT NULL
            """,
            (place_id,),
        )
        row = cur.fetchone()
        if row and row[0]:
            return row[0].isoformat()
    return None


def fetch_apify_reviews(
    token: str,
    place_id: str,
    limit: int = BATCH_SIZE,
    start_date: str | None = None,
    actor_id: str = ACTOR_ID,
    client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Panggil Apify Actor run-sync-get-dataset-items untuk mengambil ulasan terbaru."""
    if not token:
        raise ValueError("APIFY_API_TOKEN / APIFY_TOKEN belum diset di environment.")

    actor_slug = actor_id.replace("/", "~")
    url = f"https://api.apify.com/v2/acts/{actor_slug}/run-sync-get-dataset-items"
    payload: dict[str, Any] = {
        "placeIds": [place_id],
        "maxReviews": limit,
        "reviewsSort": "newest",
        "language": "id",
        "reviewsOrigin": "all",
        "personalData": False,
    }
    if start_date:
        payload["reviewsStartDate"] = start_date

    owns_client = client is None
    http = client or httpx.Client(timeout=180.0)
    try:
        resp = http.post(url, params={"token": token}, json=payload)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, list):
            raise ValueError(f"Response Apify tidak berbentuk list: {type(data).__name__}")
        return data
    finally:
        if owns_client:
            http.close()


def ingest_apify(
    conn: psycopg.Connection,
    limit: int = BATCH_SIZE,
    start_date: str | None = None,
    token: str = APIFY_TOKEN,
    actor_id: str = ACTOR_ID,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Ambil ulasan terbaru via Apify API lalu simpan ke bronze.raw_apify_reviews."""
    place_id = get_main_place_id(conn)
    effective_start = start_date or get_latest_watermark(conn, place_id)
    query_desc = f"placeId={place_id},startDate={effective_start},limit={limit}"
    run_id = _start_ingestion_run(conn, source="apify_gmaps", search_query=query_desc)

    try:
        items = fetch_apify_reviews(
            token=token,
            place_id=place_id,
            limit=limit,
            start_date=effective_start,
            actor_id=actor_id,
            client=client,
        )
        seen, inserted = _insert_bronze_rows(conn, run_id, items)
        _finish_ingestion_run(conn, run_id, status="success", total_records=seen)
        return {
            "run_id": run_id,
            "place_id": place_id,
            "start_date": effective_start,
            "limit": limit,
            "seen": seen,
            "inserted": inserted,
        }
    except Exception as exc:
        conn.rollback()
        _finish_ingestion_run(
            conn, run_id, status="failed", total_records=0, error_message=str(exc)
        )
        raise
