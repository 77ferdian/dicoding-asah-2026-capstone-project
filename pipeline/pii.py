"""Utilitas privasi & anonimisasi data reviewer sebelum masuk Bronze/Silver."""

from __future__ import annotations

import hashlib
from typing import Any

PII_FIELDS: tuple[str, ...] = ("name", "reviewerPhotoUrl", "reviewerUrl")


def hash_reviewer(reviewer_id: str | None) -> str | None:
    """Hash SHA-256 satu arah dari reviewerId. Mengembalikan None jika kosong."""
    if reviewer_id is None:
        return None
    cleaned = str(reviewer_id).strip()
    if not cleaned:
        return None
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def strip_pii(payload: dict[str, Any]) -> dict[str, Any]:
    """Hapus field PII reviewer dari payload Apify sebelum disimpan ke raw_payload."""
    return {k: v for k, v in payload.items() if k not in PII_FIELDS}
