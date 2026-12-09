"""Caching respons AI sederhana (in-memory TTL).

Kunci cache = hash(intent + parameter + hash statistik) supaya pertanyaan sama
dengan data sama tidak memanggil LLM ulang, menghemat kuota. TTL default 1 jam
(sesuai tabel `ai_cache` di rencana DB). Tidak memakai database.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

DEFAULT_TTL_SECONDS = 3600


def _stable_json(value: Any) -> str:
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    except (TypeError, ValueError):
        return json.dumps(str(value), ensure_ascii=False)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ResponseCache:
    """Cache in-memory dengan TTL per entri."""

    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS):
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: float | None = None) -> None:
        ttl = self.ttl_seconds if ttl_seconds is None else ttl_seconds
        self._store[key] = (time.monotonic() + ttl, value)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)

    @staticmethod
    def make_key(
        intent: str,
        parameters: dict | None = None,
        statistik: Any = None,
        question: str = "",
        business_name: str = "",
        aspect: str = "",
        time_range: str = "",
    ) -> str:
        """Kunci cache deterministik."""
        payload = {
            "intent": intent,
            "question": question.strip(),
            "business_name": business_name,
            "aspect": aspect,
            "time_range": time_range,
            "parameters": parameters or {},
            "statistik_hash": _hash(_stable_json(statistik)),
        }
        return _hash(_stable_json(payload))
