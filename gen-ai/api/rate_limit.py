"""In-memory sliding-window rate limiter for /chat endpoint.

Key = hash of X-API-Key (if auth enabled) else client IP.
Thread-safe, clock injectable for deterministic tests.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException, Request

_RateLimitEntry = list[float]  # timestamps of requests


@dataclass
class RateLimitConfig:
    enabled: bool
    max_requests: int
    window_seconds: int


def _get_config() -> RateLimitConfig:
    enabled = os.getenv("CHAT_RATE_LIMIT_ENABLED", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    max_requests = int(os.getenv("CHAT_RATE_LIMIT_REQUESTS", "20"))
    window_seconds = int(os.getenv("CHAT_RATE_LIMIT_WINDOW_SECONDS", "60"))
    return RateLimitConfig(
        enabled=enabled,
        max_requests=max_requests,
        window_seconds=window_seconds,
    )


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter with injectable clock."""

    def __init__(
        self,
        *,
        max_requests: int = 20,
        window_seconds: int = 60,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._buckets: dict[str, _RateLimitEntry] = defaultdict(list)

    def _make_key(self, api_key: str | None, client_host: str | None) -> str:
        """Derive rate-limit key: hash of API key if present, else IP."""
        if api_key:
            # SHA-256 truncated to 16 chars — no raw key stored
            return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
        return client_host or "anonymous"

    def check_limit(
        self, *, api_key: str | None = None, client_host: str | None = None
    ) -> tuple[bool, int, int]:
        """
        Check if request is allowed.

        Returns (allowed, remaining, retry_after_seconds).
        """
        if self.max_requests <= 0 or self.window_seconds <= 0:
            return True, self.max_requests, 0

        key = self._make_key(api_key, client_host)
        now = self._clock()
        window_start = now - self.window_seconds

        with self._lock:
            bucket = self._buckets[key]
            # drop expired timestamps
            while bucket and bucket[0] < window_start:
                bucket.pop(0)

            if len(bucket) >= self.max_requests:
                retry_after = int(bucket[0] + self.window_seconds - now) + 1
                retry_after = max(retry_after, 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = self.max_requests - len(bucket)
            return True, remaining, 0

    def reset(
        self, *, api_key: str | None = None, client_host: str | None = None
    ) -> None:
        """Clear bucket for a specific key (useful for tests)."""
        key = self._make_key(api_key, client_host)
        with self._lock:
            self._buckets.pop(key, None)

    def clear_all(self) -> None:
        """Clear all buckets (useful for tests)."""
        with self._lock:
            self._buckets.clear()


# Global limiter instance (initialized lazily on first check)
_limiter: SlidingWindowRateLimiter | None = None
_limiter_lock = threading.Lock()


def get_rate_limiter() -> SlidingWindowRateLimiter:
    """Get or create the global rate limiter with env config."""
    global _limiter
    if _limiter is None:
        with _limiter_lock:
            if _limiter is None:
                cfg = _get_config()
                _limiter = SlidingWindowRateLimiter(
                    max_requests=cfg.max_requests,
                    window_seconds=cfg.window_seconds,
                )
    return _limiter


def reset_rate_limiter_for_test(
    *,
    max_requests: int = 20,
    window_seconds: int = 60,
    clock: Callable[[], float] | None = None,
) -> SlidingWindowRateLimiter:
    """Replace global limiter with a test instance (deterministic clock)."""
    global _limiter
    with _limiter_lock:
        _limiter = SlidingWindowRateLimiter(
            max_requests=max_requests,
            window_seconds=window_seconds,
            clock=clock,
        )
    return _limiter


def _is_truthy(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "ya", "on"}


def check_rate_limit(request: Request) -> None:
    """FastAPI dependency: enforce sliding-window rate limit on /chat.

    Auth (verify_api_key) runs first; invalid API key returns 401, not 429.
    """
    if not _is_truthy(os.getenv("CHAT_RATE_LIMIT_ENABLED"), default=False):
        return  # disabled in dev/test unless env explicitly true

    limiter = get_rate_limiter()

    api_key = request.headers.get("x-api-key") or request.headers.get("X-API-Key")
    client_host = request.client.host if request.client else None

    allowed, _remaining, retry_after = limiter.check_limit(
        api_key=api_key, client_host=client_host
    )
    if not allowed:
        # instrument rate-limited requests (no PII); import lazily avoids cycles
        try:
            from generative.metrics import get_metrics_registry

            get_metrics_registry().increment("rate_limited_total")
        except Exception as _exc:  # noqa: BLE001 - metrics are best-effort
            import logging

            logging.getLogger("gen-ai-api").warning(
                "Failed to record rate-limited metric: %s", _exc
            )
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Silakan coba lagi nanti.",
            headers={"Retry-After": str(retry_after)},
        )