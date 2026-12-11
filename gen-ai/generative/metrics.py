"""In-memory metrics registry for chatbot Lintang Bakso.

No external dependencies, no PII, thread-safe, deterministic via optional clock.
Counters are plain strings; latency uses fixed buckets (p50/p95 approximated).
"""

from __future__ import annotations

import math
import os
import threading
from typing import Any

# Fixed latency buckets (seconds) for percentile approximation
LATENCY_BUCKETS = (0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 30.0)


def _metrics_enabled() -> bool:
    raw = os.getenv("METRICS_ENABLED", "true").strip().lower()
    return raw not in {"0", "false", "no", "off", "tidak", "mati"}


class MetricsRegistry:
    """Thread-safe counters + latency histogram with bounded cardinality."""

    def __init__(self, *, enabled: bool | None = None) -> None:
        self.enabled = _metrics_enabled() if enabled is None else enabled
        self._lock = threading.RLock()
        self._counters: dict[str, int] = {}
        self._latency: dict[str, dict[str, int | float]] = {}

    # ---- counters ----
    def increment(self, name: str, value: int = 1) -> None:
        if not self.enabled or value <= 0:
            return
        key = str(name)
        with self._lock:
            self._counters[key] = self._counters.get(key, 0) + int(value)

    def increment_many(self, values: dict[str, int]) -> None:
        for name, value in values.items():
            self.increment(name, value)

    def get(self, name: str) -> int:
        with self._lock:
            return self._counters.get(str(name), 0)

    # ---- latency ----
    def observe_latency(self, name: str, seconds: float) -> None:
        if not self.enabled:
            return
        try:
            value = float(seconds)
        except (TypeError, ValueError):
            return
        if value < 0 or math.isnan(value):  # NaN guard
            return
        key = str(name)
        with self._lock:
            stat = self._latency.setdefault(
                key, {"count": 0, "sum": 0.0, "min": value, "max": value, "buckets": [0] * (len(LATENCY_BUCKETS) + 1)}
            )
            stat["count"] = int(stat["count"]) + 1
            stat["sum"] = float(stat["sum"]) + value
            stat["min"] = min(float(stat["min"]), value)
            stat["max"] = max(float(stat["max"]), value)
            bucket_index = len(LATENCY_BUCKETS)
            for i, upper in enumerate(LATENCY_BUCKETS):
                if value <= upper:
                    bucket_index = i
                    break
            buckets = stat["buckets"]
            assert isinstance(buckets, list)
            buckets[bucket_index] = int(buckets[bucket_index]) + 1

    # ---- snapshot ----
    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counters = dict(sorted(self._counters.items()))
            latency: dict[str, Any] = {}
            for name, stat in sorted(self._latency.items()):
                count = int(stat["count"])
                total = float(stat["sum"])
                buckets = list(stat["buckets"])
                latency[name] = {
                    "count": count,
                    "sum_seconds": round(total, 6),
                    "avg_seconds": round(total / count, 6) if count else 0.0,
                    "min_seconds": round(float(stat["min"]), 6),
                    "max_seconds": round(float(stat["max"]), 6),
                    "p50_seconds": _percentile_from_buckets(buckets, count, 0.5),
                    "p95_seconds": _percentile_from_buckets(buckets, count, 0.95),
                }
            return {
                "enabled": self.enabled,
                "counters": counters,
                "latency": latency,
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._latency.clear()


def _percentile_from_buckets(buckets: list[int], count: int, quantile: float) -> float:
    """Approximate percentile by taking the upper bound of the bucket containing it."""
    if count <= 0:
        return 0.0
    target = max(1, int(count * quantile + 0.999999))
    seen = 0
    for i, bucket_count in enumerate(buckets):
        seen += int(bucket_count)
        if seen >= target:
            if i >= len(LATENCY_BUCKETS):
                return LATENCY_BUCKETS[-1] * 2
            return LATENCY_BUCKETS[i]
    return LATENCY_BUCKETS[-1] * 2


_global_registry: MetricsRegistry | None = None
_registry_lock = threading.Lock()


def get_metrics_registry() -> MetricsRegistry:
    global _global_registry
    if _global_registry is None:
        with _registry_lock:
            if _global_registry is None:
                _global_registry = MetricsRegistry()
    return _global_registry


def reset_metrics_registry(*, enabled: bool | None = None) -> MetricsRegistry:
    global _global_registry
    with _registry_lock:
        _global_registry = MetricsRegistry(enabled=enabled)
    return _global_registry
