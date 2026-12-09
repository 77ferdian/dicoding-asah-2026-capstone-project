"""Pengujian vector store ChromaDB untuk RAG Lintang Bakso."""

from __future__ import annotations

import csv

from generative.db import KOMPETITOR_CSV, LINTANG_CSV, load_dummy_reviews
from generative.vector_store import (
    VectorStore,
    ingest_business_profiles,
    ingest_reviews,
    search_business_profiles,
    search_reviews,
)


def _toy_embedding(texts: list[str]) -> list[list[float]]:
    """Embedding deterministik ringan untuk test; produksi memakai SentenceTransformer."""
    return [[1.0, 0.0] for _ in texts]


def _write_dummy_csv(
    path, filename: str, place_name: str, review_id: str, review: str
) -> None:
    with (path / filename).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "reviewId",
                "place_name",
                "date",
                "rating",
                "review",
                "rasa",
                "tempat",
                "harga",
                "pelayanan",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "reviewId": review_id,
                "place_name": place_name,
                "date": "2026-01-01",
                "rating": "5",
                "review": review,
                "rasa": "positif",
                "tempat": "",
                "harga": "",
                "pelayanan": "positif",
            }
        )


def test_ingest_dummy_csv_dan_filter_per_business(tmp_path):
    _write_dummy_csv(
        tmp_path,
        LINTANG_CSV,
        "Bakso Lintang",
        "lintang-1",
        "Baksonya enak dan pelayanan ramah",
    )
    _write_dummy_csv(
        tmp_path,
        KOMPETITOR_CSV,
        "Bakso Mas Roy",
        "mas-roy-1",
        "Baksonya enak tapi mahal",
    )

    reviews = load_dummy_reviews(source="all", datasets_dir=tmp_path)
    store = VectorStore(client_path=tmp_path / "chroma", embedding_fn=_toy_embedding)

    inserted = ingest_reviews(reviews=reviews, vector_store=store)
    assert inserted == 2

    mas_roy = search_reviews(
        "Baksonya enak", k=5, filter_usaha="Mas Roy", vector_store=store
    )
    assert mas_roy, "harus menemukan ulasan Mas Roy"
    assert all(
        "Mas Roy" in (hit["metadata"].get("business_name") or "") for hit in mas_roy
    )
    assert not any(
        "Bakso Lintang" == (hit["metadata"].get("business_name") or "")
        for hit in mas_roy
    )

    lintang = search_reviews(
        "rasa enak", k=3, filter_usaha="Lintang Bakso", vector_store=store
    )
    assert lintang, "harus menemukan ulasan Lintang"
    assert all(
        (hit["metadata"].get("business_name") or "").lower() == "bakso lintang"
        for hit in lintang
    )


def test_ingest_dan_search_business_profiles(tmp_path):
    store = VectorStore(client_path=tmp_path / "chroma", embedding_fn=_toy_embedding)

    inserted = ingest_business_profiles(
        profiles=[
            {
                "business_id": "mas-roy",
                "name": "Bakso Mas Roy",
                "address": "Jl. Contoh No. 1",
                "rating": 4.5,
                "pros": ["rasa enak"],
                "cons": ["harga mahal"],
            },
            {
                "business_id": "lintang",
                "name": "Bakso Lintang",
                "address": "Jl. Lintang No. 1",
                "rating": 4.2,
                "is_main": True,
            },
        ],
        vector_store=store,
    )
    assert inserted == 2

    hits = search_business_profiles(
        "kelebihan Bakso Mas Roy", k=3, filter_usaha="Mas Roy", vector_store=store
    )
    assert hits
    assert all("Mas Roy" in (hit["metadata"].get("name") or "") for hit in hits)
    assert hits[0]["document"].startswith("Bakso Mas Roy")
