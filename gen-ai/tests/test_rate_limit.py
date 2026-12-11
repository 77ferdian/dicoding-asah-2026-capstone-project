"""Unit tests for SlidingWindowRateLimiter; deterministic via injected clock."""

from api.rate_limit import (
    SlidingWindowRateLimiter,
    get_rate_limiter,
    reset_rate_limiter_for_test,
)


def _clock_at(t: float = 10.0) -> float:
    """Simple clock that returns a fixed time."""
    return t


def test_sliding_window_basic():
    current = {"t": 10.0}
    limiter = SlidingWindowRateLimiter(
        max_requests=3, window_seconds=5, clock=lambda: current["t"]
    )

    # First 3 requests allowed
    assert limiter.check_limit(api_key=None, client_host="1.2.3.4")[0] is True
    assert limiter.check_limit(api_key=None, client_host="1.2.3.4")[0] is True
    assert limiter.check_limit(api_key=None, client_host="1.2.3.4")[0] is True

    # 4th should be denied
    allowed, remaining, retry = limiter.check_limit(api_key=None, client_host="1.2.3.4")
    assert allowed is False
    assert remaining == 0
    assert retry >= 1

    # After moving past window, allowed again
    current["t"] += 6
    assert limiter.check_limit(api_key=None, client_host="1.2.3.4")[0] is True


def test_different_keys_isolated():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=5, clock=_clock_at)

    # Key A uses up its 2 slots
    assert limiter.check_limit(api_key="key_a", client_host="1.2.3.4")[0] is True
    assert limiter.check_limit(api_key="key_a", client_host="1.2.3.4")[0] is True
    # Key B is separate
    assert limiter.check_limit(api_key="key_b", client_host="5.6.7.8")[0] is True
    assert limiter.check_limit(api_key="key_b", client_host="5.6.7.8")[0] is True


def test_reset():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=5, clock=_clock_at)
    limiter.check_limit(api_key="k1", client_host="1.2.3.4")  # fills bucket
    limiter.check_limit(api_key="k1", client_host="1.2.3.4")  # fills bucket
    # now denied
    allowed, _, _ = limiter.check_limit(api_key="k1", client_host="1.2.3.4")
    assert allowed is False
    limiter.reset(api_key="k1", client_host="1.2.3.4")
    # now allowed again
    allowed, _, _ = limiter.check_limit(api_key="k1", client_host="1.2.3.4")
    assert allowed is True


def test_global_limiter_default_config():
    # Should return a SlidingWindowRateLimiter with env defaults (20/60)
    lim = get_rate_limiter()
    assert lim.max_requests == 20
    assert lim.window_seconds == 60


def test_reset_for_test():
    # Replace with deterministic instance
    lim = reset_rate_limiter_for_test(max_requests=2, window_seconds=5, clock=_clock_at)
    assert lim.check_limit(api_key="a", client_host="h")[0] is True
    assert lim.check_limit(api_key="a", client_host="h")[0] is True
    assert lim.check_limit(api_key="a", client_host="h")[0] is False