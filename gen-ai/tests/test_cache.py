"""Pengujian caching respons AI."""

import json

from generative.cache import DEFAULT_TTL_SECONDS, ResponseCache
from generative.insight import generate_insight
from generative.prompts import IN_TANYA_SENTIMEN


def test_default_ttl_1_jam():
    cache = ResponseCache()
    assert cache.ttl_seconds == 3600
    assert DEFAULT_TTL_SECONDS == 3600


def test_cache_hit_miss():
    cache = ResponseCache(ttl_seconds=100)
    assert cache.get("k") is None
    cache.set("k", {"x": 1})
    assert cache.get("k") == {"x": 1}
    cache.clear()
    assert cache.get("k") is None


def test_cache_ttl_expired():
    cache = ResponseCache(ttl_seconds=100)
    cache.set("k", "v", ttl_seconds=0)
    assert cache.get("k") is None


def test_cache_key_deterministik_dan_statistik():
    a = ResponseCache.make_key("i", question="q", statistik={"b": 2, "a": 1})
    b = ResponseCache.make_key("i", question="q", statistik={"a": 1, "b": 2})
    assert a == b
    c = ResponseCache.make_key("i", question="q", statistik={"a": 1, "b": 3})
    assert a != c


def test_generate_insight_cache_hit_tanpa_llm_ulang():
    cache = ResponseCache()
    calls = {"n": 0}

    def transport(req):
        calls["n"] += 1
        return json.dumps(
            {"executiveSummary": "ringkasan", "actionableRecommendations": ["saran"]}
        )

    reviews = [
        {
            "business_name": "Lintang Bakso",
            "sentiment": "positive",
            "rating": 5,
            "review": "enak",
            "rasa": "positive",
            "harga": None,
            "pelayanan": None,
            "tempat": None,
        }
    ]

    first = generate_insight(
        intent=IN_TANYA_SENTIMEN,
        question="gimana rasa?",
        reviews=reviews,
        transport=transport,
        cache=cache,
    )
    second = generate_insight(
        intent=IN_TANYA_SENTIMEN,
        question="gimana rasa?",
        reviews=reviews,
        transport=transport,
        cache=cache,
    )
    assert first["cached"] is False
    assert second["cached"] is True
    assert second["executiveSummary"] == "ringkasan"
    assert calls["n"] == 1
