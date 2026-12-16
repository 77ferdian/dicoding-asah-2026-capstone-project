"""Staging layer transformation: upsert bisnis dan semi-cleaning ulasan."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import psycopg

from pipeline.config import MAIN_PLACE_ID

WIB = timezone(timedelta(hours=7))
_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")


def clean_review_text(text: Any) -> str | None:
    """Semi-cleaning teks ulasan: hapus <br>, unescape HTML, rapikan whitespace."""
    if text is None:
        return None
    raw = str(text)
    if not raw.strip():
        return None
    cleaned = _BR_RE.sub(" ", raw)
    cleaned = html.unescape(cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    return cleaned or None


def _to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def _parse_published(value: Any) -> tuple[datetime | None, Any]:
    if value is None:
        return None, None
    raw = str(value).strip()
    if not raw:
        return None, None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt, dt.astimezone(WIB).date()
    except ValueError:
        return None, None


def _extract_categories(payload: dict[str, Any]) -> list[str]:
    cats = payload.get("categories")
    if isinstance(cats, list):
        return [str(c).strip() for c in cats if c and str(c).strip()]
    indexed = []
    for key, val in payload.items():
        if key.startswith("categories/") and val and str(val).strip():
            idx = _to_int(key.split("/", 1)[1])
            indexed.append((idx if idx is not None else 999, str(val).strip()))
    indexed.sort(key=lambda item: item[0])
    return [val for _, val in indexed]


def _extract_location(payload: dict[str, Any]) -> tuple[float | None, float | None]:
    loc = payload.get("location")
    if isinstance(loc, dict):
        return _to_float(loc.get("lat")), _to_float(loc.get("lng"))
    return _to_float(payload.get("location/lat")), _to_float(payload.get("location/lng"))


def _extract_review_context(payload: dict[str, Any]) -> dict[str, Any]:
    ctx = payload.get("reviewContext")
    if isinstance(ctx, dict):
        return {k: v for k, v in ctx.items() if v is not None and str(v).strip() != ""}
    out: dict[str, Any] = {}
    for key, val in payload.items():
        if key.startswith("reviewContext/") and val is not None and str(val).strip() != "":
            out[key.split("/", 1)[1]] = val
    return out


def _extract_image_urls(payload: dict[str, Any]) -> list[str]:
    urls = payload.get("reviewImageUrls")
    if isinstance(urls, list):
        return [str(u).strip() for u in urls if u and str(u).strip()]
    indexed = []
    for key, val in payload.items():
        if key.startswith("reviewImageUrls/") and val and str(val).strip():
            idx = _to_int(key.split("/", 1)[1])
            indexed.append((idx if idx is not None else 999, str(val).strip()))
    indexed.sort(key=lambda item: item[0])
    return [val for _, val in indexed]


def _extract_detailed_ratings(
    payload: dict[str, Any],
) -> tuple[float | None, float | None, float | None]:
    detailed = payload.get("reviewDetailedRating")
    if isinstance(detailed, dict):
        makanan = _to_float(detailed.get("Makanan") or detailed.get("Food"))
        layanan = _to_float(detailed.get("Layanan") or detailed.get("Service"))
        suasana = _to_float(detailed.get("Suasana") or detailed.get("Atmosphere"))
        return makanan, layanan, suasana
    return (
        _to_float(payload.get("reviewDetailedRating/Makanan")),
        _to_float(payload.get("reviewDetailedRating/Layanan")),
        _to_float(payload.get("reviewDetailedRating/Suasana")),
    )


def upsert_businesses(
    conn: psycopg.Connection, main_place_id: str = MAIN_PLACE_ID
) -> dict[str, int]:
    """Upsert master bisnis dari raw.raw_apify_reviews ke staging.businesses."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (place_id) place_id, raw_payload
              FROM raw.raw_apify_reviews
             ORDER BY place_id, scraped_at DESC NULLS LAST, id DESC
            """
        )
        rows = cur.fetchall()

    business_map: dict[str, int] = {}
    upsert_sql = """
        INSERT INTO staging.businesses (
          place_id, cid, business_profile_id, name, category_name, categories,
          is_main, rating, reviews_count, lat, lng, address, street,
          neighborhood, city, state, postal_code, country_code,
          image_url, gmaps_url, permanently_closed, temporarily_closed, source
        )
        VALUES (
          %s, %s, %s, %s, %s, %s,
          %s, %s, %s, %s, %s, %s, %s,
          %s, %s, %s, %s, %s,
          %s, %s, %s, %s, 'apify'
        )
        ON CONFLICT (place_id) DO UPDATE SET
          cid                 = COALESCE(EXCLUDED.cid, staging.businesses.cid),
          business_profile_id = COALESCE(EXCLUDED.business_profile_id, staging.businesses.business_profile_id),
          name                = EXCLUDED.name,
          category_name       = COALESCE(EXCLUDED.category_name, staging.businesses.category_name),
          categories          = COALESCE(EXCLUDED.categories, staging.businesses.categories),
          is_main             = EXCLUDED.is_main,
          rating              = COALESCE(EXCLUDED.rating, staging.businesses.rating),
          reviews_count       = COALESCE(EXCLUDED.reviews_count, staging.businesses.reviews_count),
          lat                 = COALESCE(EXCLUDED.lat, staging.businesses.lat),
          lng                 = COALESCE(EXCLUDED.lng, staging.businesses.lng),
          address             = COALESCE(EXCLUDED.address, staging.businesses.address),
          street              = COALESCE(EXCLUDED.street, staging.businesses.street),
          neighborhood        = COALESCE(EXCLUDED.neighborhood, staging.businesses.neighborhood),
          city                = COALESCE(EXCLUDED.city, staging.businesses.city),
          state               = COALESCE(EXCLUDED.state, staging.businesses.state),
          postal_code         = COALESCE(EXCLUDED.postal_code, staging.businesses.postal_code),
          country_code        = COALESCE(EXCLUDED.country_code, staging.businesses.country_code),
          image_url           = COALESCE(EXCLUDED.image_url, staging.businesses.image_url),
          gmaps_url           = COALESCE(EXCLUDED.gmaps_url, staging.businesses.gmaps_url),
          permanently_closed  = EXCLUDED.permanently_closed,
          temporarily_closed  = EXCLUDED.temporarily_closed,
          updated_at          = NOW()
        RETURNING id
    """

    with conn.cursor() as cur:
        for place_id, payload in rows:
            lat, lng = _extract_location(payload)
            categories = _extract_categories(payload) or None
            name = str(payload.get("title") or place_id).strip()
            is_main = place_id == main_place_id
            cur.execute(
                upsert_sql,
                (
                    place_id,
                    _to_int(payload.get("cid")),
                    _to_int(payload.get("businessProfileId")),
                    name,
                    payload.get("categoryName") or None,
                    categories,
                    is_main,
                    _to_float(payload.get("totalScore")),
                    _to_int(payload.get("reviewsCount")) or 0,
                    lat,
                    lng,
                    payload.get("address") or None,
                    payload.get("street") or None,
                    payload.get("neighborhood") or None,
                    payload.get("city") or None,
                    payload.get("state") or None,
                    payload.get("postalCode") or None,
                    payload.get("countryCode") or None,
                    payload.get("imageUrl") or None,
                    payload.get("url") or None,
                    _to_bool(payload.get("permanentlyClosed")),
                    _to_bool(payload.get("temporarilyClosed")),
                ),
            )
            business_map[place_id] = cur.fetchone()[0]
    conn.commit()
    return business_map


def clean_reviews(
    conn: psycopg.Connection,
    business_map: dict[str, int] | None = None,
    batch_size: int = 500,
) -> int:
    """Bersihkan ulasan Raw yang belum ada di staging.reviews_cleaned."""
    if business_map is None:
        with conn.cursor() as cur:
            cur.execute("SELECT place_id, id FROM staging.businesses")
            business_map = {row[0]: row[1] for row in cur.fetchall()}

    insert_sql = """
        INSERT INTO staging.reviews_cleaned (
          raw_id, business_id, external_review_id, reviewer_anon_id,
          is_local_guide, reviewer_total_reviews, stars, likes_count,
          rating_makanan, rating_layanan, rating_suasana,
          original_text, translated_text, clean_text,
          language, original_language, review_context, review_image_urls,
          owner_response_text, review_url, published_at, review_date, cleaning_status
        )
        VALUES (
          %s, %s, %s, %s,
          %s, %s, %s, %s,
          %s, %s, %s,
          %s, %s, %s,
          %s, %s, %s::jsonb, %s,
          %s, %s, %s, %s, %s
        )
        ON CONFLICT (external_review_id) DO NOTHING
    """

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT b.id, b.external_review_id, b.place_id, b.reviewer_anon_id, b.raw_payload
              FROM raw.raw_apify_reviews b
              LEFT JOIN staging.reviews_cleaned s
                ON s.external_review_id = b.external_review_id
             WHERE s.id IS NULL
             ORDER BY b.id ASC
            """
        )
        pending = cur.fetchall()

    total_inserted = 0
    buf: list[tuple[Any, ...]] = []
    seen_ext_ids: set[str] = set()

    def _flush(rows_buf: list[tuple[Any, ...]]) -> int:
        if not rows_buf:
            return 0
        with conn.cursor() as cur:
            cur.executemany(insert_sql, rows_buf)
            count = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
        conn.commit()
        return count

    for raw_id, ext_id, place_id, anon_id, payload in pending:
        if ext_id in seen_ext_ids:
            continue
        business_id = business_map.get(place_id)
        if not business_id:
            continue
        seen_ext_ids.add(ext_id)

        stars = _to_int(payload.get("stars"))
        if stars is not None and not (1 <= stars <= 5):
            stars = None

        orig_text = payload.get("text") or None
        if isinstance(orig_text, str) and not orig_text.strip():
            orig_text = None
        trans_text = payload.get("textTranslated") or None
        if isinstance(trans_text, str) and not trans_text.strip():
            trans_text = None
        cleaned = clean_review_text(orig_text)
        status = "cleaned" if cleaned else "no_text"

        makanan, layanan, suasana = _extract_detailed_ratings(payload)
        published_at, review_date = _parse_published(payload.get("publishedAtDate"))
        review_context = _extract_review_context(payload)
        image_urls = _extract_image_urls(payload) or None

        buf.append(
            (
                raw_id,
                business_id,
                ext_id,
                anon_id,
                _to_bool(payload.get("isLocalGuide")),
                _to_int(payload.get("reviewerNumberOfReviews")) or 0,
                stars,
                _to_int(payload.get("likesCount")) or 0,
                makanan,
                layanan,
                suasana,
                orig_text,
                trans_text,
                cleaned,
                payload.get("language") or None,
                payload.get("originalLanguage") or None,
                json.dumps(review_context, ensure_ascii=False),
                image_urls,
                payload.get("responseFromOwnerText") or None,
                payload.get("reviewUrl") or None,
                published_at,
                review_date,
                status,
            )
        )
        if len(buf) >= batch_size:
            total_inserted += _flush(buf)
            buf.clear()

    if buf:
        total_inserted += _flush(buf)

    return total_inserted
