"""Logging aman untuk chatbot feedback (JSONL).

Data yang disimpan hanya event, hash pertanyaan, intent, feedback, reason pendek,
dan status retrieval. Tidak pernah log ulasan mentah, evidence, prompt, API key.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("gen-ai-feedback")

DEFAULT_FEEDBACK_LOG_PATH = "./logs/chat_feedback.jsonl"


def _env_truthy(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "ya", "on"}


def question_hash(question: str) -> str:
    """SHA-256 stabil; pertanyaan mentah tidak disimpan."""
    return hashlib.sha256(question.strip().lower().encode("utf-8")).hexdigest()


def _clean_reason(reason: str | None, limit: int = 500) -> str | None:
    if reason is None:
        return None
    cleaned = reason.strip()
    if not cleaned:
        return None
    return cleaned[:limit]


def _feedback_store_question() -> bool:
    return _env_truthy("CHAT_FEEDBACK_STORE_QUESTION", default=False)


def append_feedback_event(event: dict[str, Any]) -> bool:
    """Append satu event ke JSONL. Selalu return bool; tidak pernah raise.

    Path ditentukan env `CHAT_FEEDBACK_LOG_PATH`, default `./logs/chat_feedback.jsonl`.
    """
    try:
        path = Path(
            os.getenv("CHAT_FEEDBACK_LOG_PATH") or DEFAULT_FEEDBACK_LOG_PATH
        ).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)

        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": str(event.get("event") or "feedback"),
            "question_hash": str(event.get("question_hash") or ""),
            "intent": str(event.get("intent") or ""),
        }

        # Boolean hanya jika disertakan
        for key in ("helpful", "degraded", "fallback_used"):
            value = event.get(key)
            if value is not None:
                payload[key] = bool(value)

        for key in ("evidence_source",):
            value = event.get(key)
            if value not in (None, ""):
                payload[key] = str(value)

        reason = _clean_reason(
            event.get("reason") if isinstance(event.get("reason"), str) else None
        )
        if reason is not None:
            payload["reason"] = reason

        # Opsional (default nonaktif); pertanyaan mentah tidak disimpan kecuali user mengaktifkan.
        if _feedback_store_question():
            raw_question = event.get("question")
            if isinstance(raw_question, str) and raw_question.strip():
                payload["question"] = raw_question.strip()[:500]

        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
        return True
    except Exception:
        logger.exception("Gagal menulis chat_feedback JSONL")
        return False
