"""Notifikasi kuota aman untuk komponen embedding + generative.

Event yang keluar tidak memuat kunci API, prompt, ulasan, query user, atau raw
provider error. Cooldown mencegah satu kuota habis membanjiri admin.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
import urllib.request
import uuid
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, Literal

logger = logging.getLogger("gen-ai-api")

QuotaComponent = Literal["embedding", "generative"]
QuotaOperation = Literal["query", "ingestion", "chat"]

_QUOTA_MARKERS = (
    "quota",
    "quota_exceeded",
    "quota exceeded",
    "kuota",
    "rate limit",
    "rate_limit",
    "rate-limit",
    "ratelimit",
    "rate_limit_exceeded",
    "rate limit exceeded",
    "429",
    "resource exhausted",
    "resource_exhausted",
    "too many requests",
    "too_many_requests",
)
_RETRY_KEYS = (
    "retry_after_seconds",
    "retry_after",
    "retry-after",
    "retryafter",
    "retry_after_ms",
    "retry_delay",
    "retry_delay_ms",
    "retry_delay_seconds",
    "retryDelay",
    "retryAfter",
    "retrydelay",
    "retrydelaymilliseconds",
    "retrydelayseconds",
    "retrydelaynanos",
    "retry-after",
    "retryafter",
)
_RETRY_CONTAINERS = (
    "details",
    "detail",
    "error",
    "errors",
    "response",
    "metadata",
    "retry_info",
    "retryinfo",
    "retryInfo",
    "retry_delay",
    "retryDelay",
)


def _text(exc: BaseException) -> str:
    return f"{type(exc).__name__} {exc}".lower().replace("-", "_")


def _status_code(exc: BaseException) -> int | None:
    candidates: list[Any] = [
        getattr(exc, "status_code", None),
        getattr(exc, "status", None),
        getattr(exc, "code", None),
        getattr(exc, "http_status", None),
    ]
    response = getattr(exc, "response", None)
    if response is not None:
        candidates.extend(
            [
                getattr(response, "status_code", None),
                getattr(response, "status", None),
                getattr(response, "code", None),
            ]
        )
    for candidate in candidates:
        if candidate is None or isinstance(candidate, bool):
            continue
        try:
            return int(str(candidate))
        except (TypeError, ValueError):
            continue
    return None


def is_quota_error(exc: BaseException) -> bool:
    """Klasifikasi quota/rate-limit; invalid key/timeout/500 bukan kuota."""
    text = _text(exc)
    normalized = text.replace("-", "_")
    invalid_key_markers = (
        "api key not valid",
        "api_key_invalid",
        "api key invalid",
        "invalid api key",
        "invalid api-key",
        "invalid key",
        "invalid-key",
        "unauthenticated",
        "unauthorized",
        "authentication failed",
        "invalid token",
    )
    if any(marker in text or marker in normalized for marker in invalid_key_markers):
        return False
    status_code = _status_code(exc)
    if status_code == 429:
        return True
    timeout_markers = ("timeout", "timed_out", "timed out", "deadline")
    is_timeout = isinstance(exc, TimeoutError) or any(
        marker in text or marker in normalized for marker in timeout_markers
    )
    if is_timeout or status_code == 500 or re.search(r"\b500\b", text):
        return False
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code.strip().lower() in {
        "quota_exceeded",
        "quota exceeded",
        "resource_exhausted",
        "resource exhausted",
        "rate_limit_exceeded",
        "rate limit exceeded",
        "too_many_requests",
        "too many requests",
    }:
        return True
    return any(marker in text or marker in normalized for marker in _QUOTA_MARKERS)


def _nonnegative_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result) or result < 0:
        return None
    return result


def _duration_value(value: Any) -> float | None:
    """Read a provider Duration; only explicitly supplied fields are converted."""
    seconds = _nonnegative_float(getattr(value, "seconds", None))
    if seconds is None:
        return None
    nanos = _nonnegative_float(getattr(value, "nanos", 0))
    total = seconds + (nanos or 0.0) / 1_000_000_000.0
    return _nonnegative_float(total)


def _duration_seconds(value: Any) -> float | None:
    """Parse detik numerik + durasi Google `1.5s` bila tersedia."""
    number = _nonnegative_float(value)
    if number is not None:
        return number
    if not isinstance(value, str):
        return _duration_value(value)
    text = value.strip().lower()
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)s", text)
    if match:
        return _nonnegative_float(match.group(1))
    return None


def _scan_retry(obj: Any, depth: int = 0) -> float | None:
    if obj is None or depth > 8:
        return None
    if isinstance(obj, Mapping):
        lowered = {str(key).lower(): key for key in obj}
        for retry_key in _RETRY_KEYS:
            source_key = lowered.get(retry_key.lower())
            if source_key is not None:
                parsed = _duration_seconds(obj.get(source_key))
                if parsed is not None:
                    if retry_key.endswith(("_ms", "milliseconds")):
                        parsed /= 1000.0
                    if retry_key.endswith("nanos"):
                        parsed /= 1_000_000_000.0
                    return parsed
        for container in _RETRY_CONTAINERS:
            source_key = lowered.get(container.lower())
            if source_key is None:
                continue
            found = _scan_retry(obj.get(source_key), depth + 1)
            if found is not None:
                return found
        return None
    if isinstance(obj, (list, tuple)):
        for item in obj:
            found = _scan_retry(item, depth + 1)
            if found is not None:
                return found
        return None
    for attr in _RETRY_KEYS:
        if hasattr(obj, attr):
            parsed = _duration_seconds(getattr(obj, attr))
            if parsed is not None:
                return parsed
    for container in _RETRY_CONTAINERS:
        if hasattr(obj, container):
            found = _scan_retry(getattr(obj, container), depth + 1)
            if found is not None:
                return found
    return None


def extract_retry_after_seconds(exc: BaseException) -> float | None:
    """Ambil retry timing dari attr/header/detail provider; jangan mengarang."""
    direct = _nonnegative_float(getattr(exc, "retry_after_seconds", None))
    if direct is not None:
        return direct
    direct = _duration_seconds(getattr(exc, "retry_after", None))
    if direct is not None:
        return direct
    direct = _duration_seconds(getattr(exc, "retryAfter", None))
    if direct is not None:
        return direct

    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if isinstance(headers, Mapping):
        for key, value in headers.items():
            if str(key).lower() == "retry-after":
                parsed = _duration_seconds(value)
                if parsed is not None:
                    return parsed
    scanned = _scan_retry(exc)
    if scanned is not None:
        return scanned
    return None


def _safe_label(value: Any, default: str = "") -> str:
    text = str(value or default).strip().lower()
    return re.sub(r"[^a-z0-9_.:/-]+", "_", text)[:80] or default


def _env_float(name: str, default: float, *, minimum: float = 0.0) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    if not math.isfinite(value) or value < minimum:
        return default
    return value


@dataclass(frozen=True)
class QuotaEvent:
    component: QuotaComponent
    provider: str
    operation: QuotaOperation
    model: str | None
    timestamp: str
    request_id: str
    retry_after_seconds: float | None
    fallback_attempted: bool = False
    fallback_used: bool = False
    fallback_provider: str | None = None
    suppressed_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class QuotaNotifier:
    """Logger + optional webhook, cooldown per component/provider/operation."""

    def __init__(
        self,
        *,
        cooldown_seconds: float | None = None,
        webhook_url: str | None = None,
        timeout_seconds: float | None = None,
        clock=time.monotonic,
    ):
        self.cooldown_seconds = (
            _env_float("QUOTA_NOTIFICATION_COOLDOWN_SECONDS", 900.0)
            if cooldown_seconds is None
            else max(0.0, float(cooldown_seconds))
        )
        self.webhook_url = (
            os.getenv("QUOTA_NOTIFICATION_WEBHOOK_URL", "").strip()
            if webhook_url is None
            else webhook_url.strip()
        )
        self.timeout_seconds = (
            _env_float("QUOTA_NOTIFICATION_TIMEOUT_SECONDS", 3.0, minimum=0.1)
            if timeout_seconds is None
            else max(0.1, float(timeout_seconds))
        )
        self._clock = clock
        self._lock = threading.RLock()
        self._last_sent: dict[tuple[str, str, str], float] = {}
        self._suppressed: dict[tuple[str, str, str], int] = {}

    def notify(
        self,
        *,
        component: QuotaComponent,
        provider: str,
        operation: QuotaOperation = "chat",
        model: str | None = None,
        retry_after_seconds: float | None = None,
        fallback_attempted: bool = False,
        fallback_used: bool = False,
        fallback_provider: str | None = None,
    ) -> QuotaEvent | None:
        key = (component, _safe_label(provider, "unknown"), operation)
        now = self._clock()
        with self._lock:
            last_sent = self._last_sent.get(key)
            if last_sent is not None and now - last_sent < self.cooldown_seconds:
                self._suppressed[key] = self._suppressed.get(key, 0) + 1
                logger.warning(
                    "KUOTA_HABIS event di-cooldown component=%s provider=%s operation=%s suppressed_count=%s",
                    component,
                    key[1],
                    operation,
                    self._suppressed[key],
                )
                return None
            suppressed_count = self._suppressed.pop(key, 0)
            self._last_sent[key] = now

        event = QuotaEvent(
            component=component,
            provider=_safe_label(provider, "unknown"),
            operation=operation,
            model=_safe_label(model) or None,
            timestamp=datetime.now(UTC).isoformat(),
            request_id=uuid.uuid4().hex,
            retry_after_seconds=_nonnegative_float(retry_after_seconds),
            fallback_attempted=bool(fallback_attempted),
            fallback_used=bool(fallback_used),
            fallback_provider=_safe_label(fallback_provider) or None,
            suppressed_count=suppressed_count,
        )
        payload = event.as_dict()
        logger.error("KUOTA_HABIS %s", json.dumps(payload, ensure_ascii=False))
        if self.webhook_url:
            self._send_webhook(payload)
        return event

    def _send_webhook(self, payload: Mapping[str, Any]) -> None:
        try:
            body = json.dumps(dict(payload), ensure_ascii=False).encode("utf-8")
            request = urllib.request.Request(
                self.webhook_url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(  # admin-configured webhook
                request, timeout=self.timeout_seconds
            ):
                pass
        except Exception:  # noqa: BLE001 - notification must never break chat
            # Jangan log URL, body, raw exception, key, prompt, atau review.
            logger.warning("Notifikasi kuota webhook gagal; aplikasi tetap berjalan.")


_default_quota_notifier: QuotaNotifier | None = None


def get_quota_notifier() -> QuotaNotifier:
    global _default_quota_notifier
    if _default_quota_notifier is None:
        _default_quota_notifier = QuotaNotifier()
    return _default_quota_notifier
