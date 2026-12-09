"""Pengujian layanan insight: statistik dari dummy/DB -> prompt -> LLM.

LLM di-mock supaya tidak butuh API key asli/ jaringan.
"""

import json

from generative.insight import compute_statistics, generate_insight
from generative.llm import LLMClient
from generative.prompts import (
    IN_ANALISIS_KOMPETITOR,
    IN_MINTA_SARAN_BISNIS,
    IN_TANYA_SENTIMEN,
)


def _reviews():
    return [
        {
            "business_name": "Lintang Bakso",
            "sentiment": "positive",
            "rating": 5,
            "rasa": "positive",
            "harga": "negative",
            "pelayanan": None,
            "tempat": None,
            "review": "enak tapi mahal",
        },
        {
            "business_name": "Lintang Bakso",
            "sentiment": "negative",
            "rating": 2,
            "rasa": None,
            "harga": None,
            "pelayanan": "negative",
            "tempat": None,
            "review": "pelayanan lama",
        },
        {
            "business_name": "Bakso Mas Roy",
            "sentiment": "positive",
            "rating": 5,
            "rasa": "positive",
            "harga": "positive",
            "pelayanan": "positive",
            "tempat": None,
            "review": "enak murah ramah",
        },
    ]


def test_compute_statistics_total_dan_aspek():
    stats = compute_statistics(_reviews())
    assert stats["total_reviews"] == 3
    assert stats["sentiment_distribution"]["positive"] == 2
    assert stats["sentiment_distribution"]["negative"] == 1
    aspek = stats["aspect_breakdown"]
    assert aspek["rasa"]["positive"] == 2
    assert aspek["harga"]["negative"] == 1
    assert aspek["harga"]["positive"] == 1
    assert aspek["pelayanan"]["negative"] == 1
    assert aspek["tempat"]["not_mentioned"] == 3


def test_compute_statistics_per_business():
    stats = compute_statistics(_reviews())
    per = stats["per_business"]
    assert per["Lintang Bakso"]["total_reviews"] == 2
    assert per["Bakso Mas Roy"]["total_reviews"] == 1
    assert per["Bakso Mas Roy"]["aspect_breakdown"]["pelayanan"]["positive"] == 1


def test_generate_insight_memanggil_llm_dengan_prompt_dan_mengembalikan_struktur():
    dilihat = {}

    def transport(req):
        dilihat["prompt"] = req.prompt
        return json.dumps(
            {
                "executiveSummary": "Rasa Lintang Bakso kuat; harga dikeluhkan.",
                "actionableRecommendations": ["Review harga.", "Pertahankan rasa."],
            }
        )

    client = LLMClient(api_key="k", transport=transport)
    result = generate_insight(
        intent=IN_TANYA_SENTIMEN,
        question="Gimana sentimen pelayanan?",
        reviews=_reviews(),
        business_name="Lintang Bakso",
        llm_client=client,
    )
    assert result["executiveSummary"] == "Rasa Lintang Bakso kuat; harga dikeluhkan."
    assert result["actionableRecommendations"] == ["Review harga.", "Pertahankan rasa."]
    # statistik disisipkan ke prompt
    assert "total_reviews" in dilihat["prompt"] or "total" in dilihat["prompt"]
    assert "Lintang Bakso" in dilihat["prompt"]
    assert "Gimana sentimen pelayanan?" in dilihat["prompt"]


def test_generate_insight_saran_bisnis_dan_kompetitor_intent():
    def transport(req):
        return json.dumps({"executiveSummary": "ok", "actionableRecommendations": []})

    client = LLMClient(api_key="k", transport=transport)
    for intent in (IN_MINTA_SARAN_BISNIS, IN_ANALISIS_KOMPETITOR):
        result = generate_insight(
            intent=intent, question="?", reviews=_reviews(), llm_client=client
        )
        assert result["executiveSummary"] == "ok"
        assert isinstance(result["actionableRecommendations"], list)


def test_generate_insight_non_json_fallback():
    client = LLMClient(api_key="k", transport=lambda req: "Ringkasan bebas tanpa JSON.")
    result = generate_insight(
        intent=IN_TANYA_SENTIMEN, question="?", reviews=_reviews(), llm_client=client
    )
    assert result["executiveSummary"] == "Ringkasan bebas tanpa JSON."
    assert result["actionableRecommendations"] == []
