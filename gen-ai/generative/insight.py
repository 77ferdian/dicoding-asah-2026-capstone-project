"""Layanan insight generative.

Alur: statistik ulasan -> template prompt -> LLM -> ringkasan eksekutif + saran.
Statistik dihitung dari data yang sudah ditarik dari DB atau dari dummy CSV
(`generative.db`). Output diharapkan JSON; fallback aman bila LLM tidak JSON.
"""
from __future__ import annotations

import json
from typing import Any, Iterable, Mapping, Optional

from generative.cache import ResponseCache
from generative.llm import LLMClient
from generative.prompts import render

ASPECTS = ("rasa", "harga", "pelayanan", "tempat")
_SENTIMENT_VALUES = {"positive", "positif", "pos", "+"}  # normalisasi
_NEGATIVE_VALUES = {"negative", "negatif", "neg", "-"}

_OUTPUT_JSON = (
    "\n\nOUTPUT JSON WAJIB\n"
    "Kembalikan hanya JSON valid (tanpa markdown, tanpa teks tambahan) dengan bentuk:\n"
    '{"executiveSummary": "string", "actionableRecommendations": ["string", "..."]}\n'
    "executiveSummary: ringkasan singkat kondisi. "
    "actionableRecommendations: daftar tindakan konkret untuk pemilik UMKM."
)


def _norm_sentiment(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    if text in _SENTIMENT_VALUES:
        return "positive"
    if text in _NEGATIVE_VALUES:
        return "negative"
    if text in {"neutral", "not_mentioned", "not mentioned"}:
        return "not_mentioned"
    return None


def _norm_aspect(value: Any) -> Optional[str]:
    sent = _norm_sentiment(value)
    return sent if sent in ("positive", "negative") else None


def _empty_breakdown() -> dict:
    return {"positive": 0, "negative": 0, "not_mentioned": 0, "positive_share": None}


def _breakdown_from_reviews(reviews: Iterable[Mapping[str, Any]]) -> dict:
    breakdown = {aspect: _empty_breakdown() for aspect in ASPECTS}
    for review in reviews:
        for aspect in ASPECTS:
            label = _norm_aspect(review.get(aspect))
            if label is None:
                breakdown[aspect]["not_mentioned"] += 1
            else:
                breakdown[aspect][label] += 1
    for aspect in ASPECTS:
        mentioned = breakdown[aspect]["positive"] + breakdown[aspect]["negative"]
        breakdown[aspect]["positive_share"] = (
            round(breakdown[aspect]["positive"] / mentioned, 4) if mentioned else None
        )
    return breakdown


def _overall_from_review(review: Mapping[str, Any]) -> Optional[str]:
    sent = _norm_sentiment(review.get("sentiment"))
    if sent in ("positive", "negative"):
        return sent
    rating = review.get("rating")
    if rating is not None:
        try:
            value = float(rating)
        except (TypeError, ValueError):
            return None
        if value >= 4:
            return "positive"
        if value <= 3:
            return "negative"
    return None


def _stats_for(reviews: list[Mapping[str, Any]]) -> dict:
    sentiment_distribution = {"positive": 0, "negative": 0, "not_mentioned": 0}
    for review in reviews:
        sent = _overall_from_review(review)
        if sent in ("positive", "negative"):
            sentiment_distribution[sent] += 1
        else:
            sentiment_distribution["not_mentioned"] += 1
    return {
        "total_reviews": len(reviews),
        "sentiment_distribution": sentiment_distribution,
        "aspect_breakdown": _breakdown_from_reviews(reviews),
    }


def compute_statistics(reviews: Iterable[Mapping[str, Any]]) -> dict:
    """Hitung statistik dari daftar ulasan.

    Mendukung kolom `sentiment` (positive/negative/positif/negatif) atau `rating`,
    nama bisnis `business_name` atau `place_name`, dan aspek
    `rasa`, `harga`, `pelayanan`, `tempat` (`positive`/`negative`/`positif`/`negatif`/kosong).
    """
    items = [dict(r) for r in reviews if r is not None]
    stats = _stats_for(items)
    per_business: dict[str, dict] = {}
    for review in items:
        name = str(review.get("business_name") or review.get("place_name") or "tidak diketahui").strip()
        per_business.setdefault(name, []).append(review)
    stats["per_business"] = {
        name: _stats_for(group) for name, group in sorted(per_business.items())
    }
    return stats


def _format_evidence(reviews: list[Mapping[str, Any]], limit: int = 8) -> str:
    if not reviews:
        return "Tidak ada bukti ulasan tersedia."
    lines = []
    for review in reviews[:limit]:
        name = review.get("business_name") or review.get("place_name") or ""
        text = str(review.get("review") or review.get("review_text") or "").strip()
        if not text:
            continue
        aspek = [a for a in ASPECTS if _norm_aspect(review.get(a))]
        lines.append(f"- {name}: \"{text}\" (aspek: {', '.join(aspek) or 'umum'})")
    return "\n".join(lines) if lines else "Tidak ada bukti ulasan tersedia."


def _parse_insight(raw: str) -> dict:
    text = raw.strip()
    # buang fence markdown bila ada
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                data = json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return {"executiveSummary": raw.strip(), "actionableRecommendations": []}
        else:
            return {"executiveSummary": raw.strip(), "actionableRecommendations": []}
    if not isinstance(data, dict):
        return {"executiveSummary": raw.strip(), "actionableRecommendations": []}
    summary = data.get("executiveSummary") or data.get("executive_summary") or ""
    recs = data.get("actionableRecommendations") or data.get("actionable_recommendations") or []
    if not isinstance(summary, str):
        summary = str(summary)
    if not isinstance(recs, list):
        recs = [str(recs)]
    recs = [str(r).strip() for r in recs if str(r).strip()]
    return {"executiveSummary": summary.strip(), "actionableRecommendations": recs}


def _compact_per_business(per_business: Mapping[str, dict], limit: int = 8) -> dict:
    """Ambil hanya `limit` bisnis dengan ulasan terbanyak untuk prompt."""
    names = sorted(per_business, key=lambda n: per_business[n].get("total_reviews", 0), reverse=True)
    return {name: per_business[name] for name in names[:limit]}


def generate_insight(
    intent: str,
    question: str,
    reviews: Iterable[Mapping[str, Any]],
    business_name: str = "Lintang Bakso",
    aspect: str = "semua aspek",
    time_range: str = "all",
    llm_client: Optional[LLMClient] = None,
    transport=None,
    evidence_limit: int = 4,
    cache: Optional[ResponseCache] = None,
) -> dict:
    """Bangun prompt terstruktur + panggil LLM; kembalikan insight terstruktur.

    `reviews` adalah ulasan mentah (dari DB atau dummy). `llm_client` bisa disuntikkan;
    kalau kosong, dibuat `LLMClient(transport=transport)`.
    """
    items = [dict(r) for r in reviews if r is not None]
    stats = compute_statistics(items)
    # Prompt harus ringkas agar tidak melebihi batas; per_business hanya untuk analisis kompetitor.
    prompt_stats = {k: v for k, v in stats.items() if k != "per_business"}
    if intent == "analisis_kompetitor":
        prompt_stats["per_business"] = _compact_per_business(stats.get("per_business", {}), limit=5)

    cache_key = None
    if cache is not None:
        cache_key = ResponseCache.make_key(
            intent=intent,
            question=question,
            business_name=business_name,
            aspect=aspect,
            time_range=time_range,
            statistik=stats,
            parameters={"evidence_limit": evidence_limit},
        )
        cached = cache.get(cache_key)
        if cached is not None:
            out = dict(cached)
            out["cached"] = True
            return out

    context = {
        "question": question,
        "business_name": business_name,
        "aspect": aspect,
        "time_range": time_range,
        "statistik": json.dumps(prompt_stats, ensure_ascii=False),
        "evidence": _format_evidence(items, limit=evidence_limit),
    }
    prompt = render(intent, context) + _OUTPUT_JSON
    client = llm_client or LLMClient(transport=transport)
    raw = client.generate(prompt)
    insight = _parse_insight(raw)
    insight["statistik"] = stats
    insight["cached"] = False
    if cache is not None and cache_key is not None:
        cache.set(cache_key, insight)
    return insight
