"""Unit tests for in-memory metrics registry."""

from generative.metrics import MetricsRegistry, reset_metrics_registry


def test_counter_increment():
    m = MetricsRegistry(enabled=True)
    m.increment("chat_requests_total")
    m.increment("chat_requests_total", 2)
    assert m.get("chat_requests_total") == 3


def test_disabled_noop():
    m = MetricsRegistry(enabled=False)
    m.increment("x")
    m.observe_latency("lat", 1.0)
    snap = m.snapshot()
    assert snap["enabled"] is False
    assert snap["counters"] == {}
    assert snap["latency"] == {}


def test_latency_snapshot_percentiles():
    m = MetricsRegistry(enabled=True)
    for value in (0.01, 0.05, 0.1, 0.5, 1.0, 5.0):
        m.observe_latency("chat_latency", value)
    snap = m.snapshot()
    stat = snap["latency"]["chat_latency"]
    assert stat["count"] == 6
    assert stat["min_seconds"] == 0.01
    assert stat["max_seconds"] == 5.0
    assert stat["p50_seconds"] > 0
    assert stat["p95_seconds"] >= stat["p50_seconds"]


def test_snapshot_is_copy_not_live():
    m = MetricsRegistry(enabled=True)
    m.increment("a")
    snap = m.snapshot()
    m.increment("a")
    assert snap["counters"]["a"] == 1


def test_reset():
    m = MetricsRegistry(enabled=True)
    m.increment("a")
    m.observe_latency("l", 0.1)
    m.reset()
    snap = m.snapshot()
    assert snap["counters"] == {}
    assert snap["latency"] == {}


def test_env_disabled(monkeypatch):
    monkeypatch.setenv("METRICS_ENABLED", "false")
    m = MetricsRegistry()
    assert m.enabled is False


def test_global_reset():
    m = reset_metrics_registry(enabled=True)
    assert m.enabled is True
    m.increment("global")
    assert m.get("global") == 1
