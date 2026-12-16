from __future__ import annotations

import csv
import json
from pathlib import Path

import httpx
import pytest

from pipeline.raw import fetch_apify_reviews
from pipeline.config import MAIN_PLACE_ID, get_default_csv_paths
from pipeline.analytics import ModelRegistry
from pipeline.pii import hash_reviewer, strip_pii
from pipeline.staging import (
    _extract_categories,
    _extract_detailed_ratings,
    _extract_image_urls,
    _extract_location,
    _extract_review_context,
    clean_review_text,
)


def test_hash_reviewer_deterministic():
    h1 = hash_reviewer("106833772378732355960")
    h2 = hash_reviewer("106833772378732355960")
    assert h1 == h2
    assert len(h1) == 64
    assert hash_reviewer(None) is None
    assert hash_reviewer("   ") is None


def test_strip_pii_removes_sensitive_fields():
    raw = {
        "reviewId": "rev1",
        "name": "Budi Santoso",
        "reviewerPhotoUrl": "https://lh3.googleusercontent.com/photo",
        "reviewerUrl": "https://maps.google.com/contrib/123",
        "text": "Bakso enak sekali",
        "stars": 5,
    }
    cleaned = strip_pii(raw)
    assert "name" not in cleaned
    assert "reviewerPhotoUrl" not in cleaned
    assert "reviewerUrl" not in cleaned
    assert cleaned["reviewId"] == "rev1"
    assert cleaned["text"] == "Bakso enak sekali"


def test_clean_review_text():
    assert clean_review_text(None) is None
    assert clean_review_text("   ") is None
    raw = "Enak banget!<br><br>Pelayanan ramah &amp; cepat.<br/>Porsi pas."
    expected = "Enak banget! Pelayanan ramah & cepat. Porsi pas."
    assert clean_review_text(raw) == expected


def test_get_default_csv_paths(tmp_path: Path):
    (tmp_path / "Bakso Lintang.csv").write_text("a,b\n1,2", encoding="utf-8")
    (tmp_path / "Bakso Kantor Pos.csv").write_text("a,b\n3,4", encoding="utf-8")
    found = get_default_csv_paths(tmp_path)
    assert len(found) == 2
    assert [p.name for p in found] == ["Bakso Lintang.csv", "Bakso Kantor Pos.csv"]


def test_extractors_support_both_csv_and_api_shapes():
    csv_row = {
        "categories/0": "Restoran Bakso",
        "categories/1": "Restoran Mie",
        "location/lat": "-7.3175289",
        "location/lng": "112.722269",
        "reviewContext/Jenis makanan": "Makan siang",
        "reviewContext/Parkir": "",
        "reviewImageUrls/0": "https://img/0.jpg",
        "reviewImageUrls/2": "https://img/2.jpg",
        "reviewDetailedRating/Makanan": "5",
        "reviewDetailedRating/Layanan": "4",
        "reviewDetailedRating/Suasana": "5",
    }
    assert _extract_categories(csv_row) == ["Restoran Bakso", "Restoran Mie"]
    assert _extract_location(csv_row) == (-7.3175289, 112.722269)
    assert _extract_review_context(csv_row) == {"Jenis makanan": "Makan siang"}
    assert _extract_image_urls(csv_row) == ["https://img/0.jpg", "https://img/2.jpg"]
    assert _extract_detailed_ratings(csv_row) == (5.0, 4.0, 5.0)

    api_row = {
        "categories": ["Restoran Bakso"],
        "location": {"lat": -7.31, "lng": 112.72},
        "reviewContext": {"Visit type": "Dine in", "Empty": ""},
        "reviewImageUrls": ["https://img/a.jpg"],
        "reviewDetailedRating": {"Food": 5, "Service": 4, "Atmosphere": 3},
    }
    assert _extract_categories(api_row) == ["Restoran Bakso"]
    assert _extract_location(api_row) == (-7.31, 112.72)
    assert _extract_review_context(api_row) == {"Visit type": "Dine in"}
    assert _extract_image_urls(api_row) == ["https://img/a.jpg"]
    assert _extract_detailed_ratings(api_row) == (5.0, 4.0, 3.0)


def test_fetch_apify_reviews_requires_token():
    with pytest.raises(ValueError, match="APIFY_API_TOKEN"):
        fetch_apify_reviews(token="", place_id="ChIJtest")


def test_fetch_apify_reviews_mocked():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "token=secret" in str(request.url)
        body = json.loads(request.read())
        assert body["placeIds"] == ["ChIJtest"]
        assert body["maxReviews"] == 100
        assert body["reviewsStartDate"] == "2026-01-01"
        return httpx.Response(
            200,
            json=[
                {"reviewId": "r1", "placeId": "ChIJtest", "text": "mantap", "stars": 5}
            ],
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        items = fetch_apify_reviews(
            token="secret",
            place_id="ChIJtest",
            limit=100,
            start_date="2026-01-01",
            client=client,
        )
    assert len(items) == 1
    assert items[0]["reviewId"] == "r1"


def test_real_csv_row_and_model_registry():
    sample_csv = Path("/home/abanggga/Projects/Dicoding_CP/Bakso Lintang.csv")
    if not sample_csv.exists():
        pytest.skip("Sample CSV not present")
    with sample_csv.open(encoding="utf-8-sig", newline="") as fp:
        first_row = next(csv.DictReader(fp))
    assert first_row["placeId"] == MAIN_PLACE_ID
    stripped = strip_pii(first_row)
    assert "name" not in stripped
    assert hash_reviewer(first_row["reviewerId"]) is not None

    registry = ModelRegistry()
    preds = registry.analyze_many(
        ["Baksonya enak banget, harga terjangkau, pelayanan ramah, tempat bersih"],
        min_confidence=0.7,
    )
    assert len(preds) == 1
    assert set(preds[0]["aspects"].keys()) == {"rasa", "tempat", "harga", "pelayanan"}
