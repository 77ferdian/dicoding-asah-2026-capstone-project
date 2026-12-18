"""Layanan insight generative.

Alur: statistik ulasan -> template prompt -> LLM -> ringkasan eksekutif + saran.
Statistik dihitung dari data yang sudah ditarik dari DB atau dari dummy CSV
(`generative.db`). Output diharapkan JSON; fallback aman bila LLM tidak JSON.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from generative.cache import ResponseCache
from generative.errors import (
    EmbeddingError,
    LLMError,
    LLMInvalidInputError,
    LLMQuotaExceededError,
)
from generative.llm import LLMClient
from generative.prompts import render
from generative.vector_store import (
    RetrievalResult,
    _keyword_score,
    _name_matches,
    search_reviews_with_fallback,
)

ASPECTS = ("rasa", "harga", "pelayanan", "tempat")
_SENTIMENT_VALUES = {"positive", "positif", "pos", "+"}  # normalisasi
_NEGATIVE_VALUES = {"negative", "negatif", "neg", "-"}

DI_LUAR_KONTEKS = "di_luar_konteks"
VALID_INTENTS = (
    "tanya_sentimen",
    "minta_saran_bisnis",
    "analisis_kompetitor",
    DI_LUAR_KONTEKS,
)
IN_CONTEXT_INTENTS = (
    "tanya_sentimen",
    "minta_saran_bisnis",
    "analisis_kompetitor",
)

_DI_LUAR_KONTEKS_ANSWER = (
    "Maaf, saya hanya bisa membantu pertanyaan seputar Lintang Bakso dan ulasan "
    "pelanggannya (rasa, harga, pelayanan, tempat, sentimen, saran bisnis, atau "
    "perbandingan dengan kompetitor berdasarkan ulasan). Pertanyaan di luar konteks "
    "itu tidak bisa saya jawab."
)
_EMPTY_EVIDENCE = "Tidak ada bukti ulasan tersedia."
_NO_MATCH_WARNING = (
    "Tidak ada bukti ulasan relevan yang cocok; katakan data tidak cukup "
    "dan jangan mengarang."
)
_EMBEDDING_FAILED_MSG = (
    "Embedding Gemini tidak tersedia; pencarian kata kunci tidak menemukan bukti "
    "relevan yang bisa diandalkan. Silakan coba lagi nanti."
)
_EMBEDDING_QUOTA_MSG = (
    "Kuota embedding Gemini sedang habis; pencarian kata kunci tidak menemukan "
    "bukti relevan. Coba lagi nanti."
)
_EMBEDDING_SLOW_MSG = (
    "Embedding Gemini terlambat; pencarian kata kunci tidak menemukan bukti "
    "relevan. Coba lagi nanti."
)

_OUTPUT_JSON = (
    "\n\nOUTPUT JSON WAJIB\n"
    "Kembalikan hanya JSON valid (tanpa markdown, tanpa teks tambahan) dengan bentuk:\n"
    '{"executiveSummary": "string", "actionableRecommendations": ["string", "..."]}\n'
    "executiveSummary: ringkasan singkat kondisi. "
    "actionableRecommendations: daftar tindakan konkret untuk pemilik UMKM.\n"
    "Jawab dalam bahasa Indonesia bisnis. Gunakan hanya STATISTIK, BUKTI ULASAN, "
    "dan profil kompetitor yang diberikan. Jangan mengarang angka, ulasan, kompetitor, "
    "atau bukti. Bila bukti tidak cukup, katakan data tidak cukup."
)


def _norm_sentiment(value: Any) -> str | None:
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


def _norm_aspect(value: Any) -> str | None:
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


def _overall_from_review(review: Mapping[str, Any]) -> str | None:
    sent = _norm_sentiment(review.get("sentiment"))
    if sent in ("positive", "negative"):
        return sent
    rating: Any = None
    for key in ("rating", "rating_bintang", "stars", "review_rating"):
        if review.get(key) is not None:
            rating = review.get(key)
            break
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


def _stats_for(reviews: Sequence[Mapping[str, Any]]) -> dict:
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
    per_business: dict[str, list[Mapping[str, Any]]] = {}
    for review in items:
        name = str(
            review.get("business_name") or review.get("place_name") or "tidak diketahui"
        ).strip()
        per_business.setdefault(name, []).append(review)
    stats["per_business"] = {
        name: _stats_for(group) for name, group in sorted(per_business.items())
    }
    return stats


def _clip_text(text: str, limit: int) -> str:
    clean = text.strip()
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 1)].rstrip() + "…"


def _review_text(review: Mapping[str, Any]) -> str:
    for key in ("document", "review", "review_text", "clean_text", "original_text"):
        text = str(review.get(key) or "").strip()
        if text:
            return text
    return ""


def _review_rating(review: Mapping[str, Any]) -> float | None:
    metadata = review.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    for key in (
        "rating_bintang",
        "stars",
        "rating",
        "review_rating",
        "rating_star",
    ):
        value = review.get(key, metadata.get(key))
        if value in (None, ""):
            continue
        try:
            return float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
    return None


def _aspect_details(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    if not value:
        return {}
    decoded = value
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError:
            return {}
    if isinstance(decoded, Mapping):
        return dict(decoded)
    if isinstance(decoded, list):
        result: dict[str, Any] = {}
        for item in decoded:
            if not isinstance(item, Mapping):
                continue
            aspect = item.get("aspect") or item.get("name") or item.get("key")
            if not aspect:
                continue
            label = (
                item.get("label")
                or item.get("sentimen")
                or item.get("sentiment")
                or item.get("value")
                or "not_mentioned"
            )
            result[str(aspect)] = label
        return result
    return {}


def _aspek(review: Mapping[str, Any]) -> list[str]:
    metadata = review.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    raw_aspect_sentiment = review.get("aspek_sentimen", metadata.get("aspek_sentimen"))
    metadata_aspects = _aspect_details(raw_aspect_sentiment)
    result: list[str] = []
    for aspect in ASPECTS:
        mentioned_on_review = _norm_aspect(review.get(aspect) or metadata.get(aspect))
        mentioned_in_metadata = aspect in metadata_aspects and metadata_aspects.get(
            aspect
        ) not in (None, "", "not_mentioned", "uncertain")
        if mentioned_on_review or mentioned_in_metadata:
            result.append(aspect)
    return result


def _sentiment(review: Mapping[str, Any]) -> str:
    metadata = review.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    merged = {**metadata, **review}
    sentiment = _norm_sentiment(
        merged.get("sentiment") or merged.get("sentimen") or merged.get("label")
    )
    if sentiment in ("positive", "negative"):
        return sentiment
    overall = _overall_from_review(merged)
    return overall or sentiment or "not_mentioned"


def _review_business_name(review: Mapping[str, Any]) -> str:
    metadata = review.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    return str(
        review.get("business_name")
        or review.get("place_name")
        or review.get("name")
        or metadata.get("business_name")
        or metadata.get("name")
        or metadata.get("place_name")
        or ""
    ).strip()


def _hit_name(hit: Mapping[str, Any]) -> str:
    metadata = hit.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    return str(
        metadata.get("business_name")
        or metadata.get("name")
        or metadata.get("place_name")
        or hit.get("business_name")
        or hit.get("name")
        or ""
    ).strip()


def _matches_name(name: str, filter_usaha: str) -> bool:
    return bool(name.strip()) and _name_matches(name, filter_usaha)


def _canonical_allowed_name(name: str, allowed_names: Sequence[str]) -> str | None:
    for allowed in allowed_names:
        if _matches_name(name, allowed):
            return allowed
    return None


def _collection_business_names(collection: Any) -> list[str]:
    if collection is None:
        return []
    try:
        raw = collection.get(include=["metadatas"])
    except Exception:  # noqa: BLE001 - best effort competitor discovery
        return []
    metadatas = raw.get("metadatas") or []
    names: list[str] = []
    for metadata in metadatas:
        if not isinstance(metadata, Mapping):
            continue
        name = str(
            metadata.get("business_name")
            or metadata.get("name")
            or metadata.get("place_name")
            or ""
        ).strip()
        if name and name not in names:
            names.append(name)
    return names


def _known_business_names(
    reviews: Sequence[Mapping[str, Any]], business_name: str, vector_store: Any | None
) -> list[str]:
    names: list[str] = []
    for candidate in [
        business_name,
        *[_review_business_name(review) for review in reviews],
    ]:
        clean = candidate.strip()
        if clean and clean not in names:
            names.append(clean)
    if vector_store is not None:
        for candidate in _collection_business_names(
            getattr(vector_store, "reviews_collection", None)
        ):
            if candidate not in names:
                names.append(candidate)
    return names


def _competitor_names(
    reviews: Sequence[Mapping[str, Any]], business_name: str, vector_store: Any | None
) -> list[str]:
    competitors: list[str] = []
    for name in _known_business_names(reviews, business_name, vector_store):
        if _matches_name(name, business_name):
            continue
        if name not in competitors:
            competitors.append(name)
    return competitors


def _has_selected_aspect(aspect: str | None) -> bool:
    if aspect is None:
        return False
    return aspect.strip().lower() not in {
        "",
        "all",
        "semua",
        "semua aspek",
        "semua_aspek",
        "umum",
        "none",
        "tidak ada",
    }


def _retrieval_query(
    intent: str,
    question: str,
    business_name: str,
    aspect: str,
    time_range: str,
) -> str:
    parts = [question.strip(), business_name.strip()]
    if _has_selected_aspect(aspect):
        parts.append(aspect.strip())
    if time_range and time_range.strip().lower() not in {"", "all", "semua", "none"}:
        parts.append(time_range.strip())
    if intent == "analisis_kompetitor":
        parts.append("kompetitor perbandingan")
    return " ".join(part for part in parts if part)


def _isolate_business_hits(
    items: Sequence[Mapping[str, Any]],
    *,
    intent: str,
    business_name: str,
    allowed_names: Sequence[str],
    limit: int,
) -> list[dict[str, Any]]:
    isolated: list[dict[str, Any]] = []
    for raw_hit in items:
        hit = dict(raw_hit)
        hit_name = _hit_name(hit)
        if intent == "analisis_kompetitor":
            match = _canonical_allowed_name(
                hit_name, list(allowed_names) or [business_name]
            )
        else:
            match = business_name if _matches_name(hit_name, business_name) else None
        if match is None:
            continue
        isolated.append(hit)
    if intent == "analisis_kompetitor":
        return _round_robin_competitor_hits(isolated, allowed_names, limit)
    return isolated[:limit]


def _round_robin_competitor_hits(
    items: Sequence[Mapping[str, Any]], allowed_names: Sequence[str], limit: int
) -> list[dict[str, Any]]:
    if not items:
        return []
    names = list(allowed_names)
    groups: dict[str, list[dict[str, Any]]] = {name: [] for name in names}
    for item in items:
        match = _canonical_allowed_name(_hit_name(item), names)
        if match is not None:
            groups[match].append(dict(item))
    selected: list[dict[str, Any]] = []
    index = 0
    while len(selected) < limit:
        added = False
        for name in names:
            group = groups.get(name, [])
            if index < len(group):
                selected.append(group[index])
                added = True
                if len(selected) >= limit:
                    break
        if not added:
            break
        index += 1
    return selected


def _retrieval_source(result: RetrievalResult) -> str:
    if result.evidence_source:
        return result.evidence_source
    if result.degraded:
        return "keyword_fallback" if result.items else "keyword_fallback_no_match"
    return "semantic_chroma" if result.items else "no_match"


def _profile_name(profile: Mapping[str, Any]) -> str:
    metadata = profile.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    return str(
        metadata.get("name")
        or metadata.get("business_name")
        or metadata.get("place_name")
        or profile.get("name")
        or profile.get("business_name")
        or profile.get("place_name")
        or ""
    ).strip()


def _chroma_profile_candidates(collection: Any) -> list[dict[str, Any]]:
    if collection is None:
        return []
    try:
        raw = collection.get(include=["documents", "metadatas"])
    except Exception:  # noqa: BLE001 - fallback profil tetap bisa dari review
        return []
    ids = raw.get("ids") or []
    documents = raw.get("documents") or []
    metadatas = raw.get("metadatas") or []
    candidates: list[dict[str, Any]] = []
    for index, doc_id in enumerate(ids):
        document = documents[index] if index < len(documents) else ""
        metadata = metadatas[index] if index < len(metadatas) else {}
        candidates.append(
            {
                "id": str(doc_id or ""),
                "document": str(document or ""),
                "metadata": dict(metadata or {}),
                "distance": None,
            }
        )
    return candidates


def _fallback_profiles_from_reviews(
    reviews: Sequence[Mapping[str, Any]], names: Sequence[str]
) -> list[dict[str, Any]]:
    profiles: list[dict[str, Any]] = []
    for name in names:
        name_reviews = [
            review
            for review in reviews
            if _matches_name(_review_business_name(review), name)
        ]
        if not name_reviews:
            continue
        ratings = [_review_rating(review) for review in name_reviews]
        numeric_ratings = [
            value for value in ratings if value is not None and value > 0
        ]
        snippets = [
            _review_text(review) for review in name_reviews if _review_text(review)
        ][:2]
        document = name
        if snippets:
            document = name + "\n" + "\n".join(snippets)
        profiles.append(
            {
                "id": "fallback-profile-" + name,
                "document": document,
                "metadata": {
                    "name": name,
                    "business_name": name,
                    "rating": (
                        round(sum(numeric_ratings) / len(numeric_ratings), 2)
                        if numeric_ratings
                        else 0
                    ),
                    "pros": [],
                    "cons": [],
                    "dominant_keywords": [],
                },
            }
        )
    return profiles


def _retrieve_competitor_profiles(
    question: str,
    business_name: str,
    competitor_names: Sequence[str],
    *,
    k: int = 3,
    vector_store: Any | None = None,
    embedding_failed: bool = False,
    fallback_reviews: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Ambil profil + ringkasan kompetitor per usaha; tanpa cross-business leakage."""
    names: list[str] = []
    for name in [business_name, *competitor_names]:
        if name.strip() and name not in names:
            names.append(name)
    if not names:
        return []

    store = vector_store
    if store is None:
        from generative.vector_store import get_vector_store

        store = get_vector_store()
    reviews = [
        dict(review) for review in (fallback_reviews or []) if review is not None
    ]
    k = max(1, int(k))
    query_k = max(k, len(names))
    hits: list[dict[str, Any]] = []

    if not embedding_failed:
        try:
            hits = [
                dict(hit)
                for hit in store.search_business_profiles(
                    query=question, k=query_k, filter_usaha=None
                )
            ]
        except EmbeddingError:
            embedding_failed = True
            hits = []
        except Exception:  # noqa: BLE001 - profil opsional; bukti ulasan tetap valid
            hits = []

    collection = getattr(store, "business_profiles_collection", None)
    keyword_candidates = _chroma_profile_candidates(collection)
    for candidate in keyword_candidates:
        candidate["retrieval"] = "keyword_fallback"
    fallback_profiles = _fallback_profiles_from_reviews(reviews, names)
    for candidate in fallback_profiles:
        candidate["retrieval"] = "keyword_fallback"
    combined = [*hits, *keyword_candidates, *fallback_profiles]

    selected: list[dict[str, Any]] = []
    for name in names:
        matching = [hit for hit in combined if _matches_name(_profile_name(hit), name)]
        if not matching:
            continue
        # Semantic hits lebih dulu; keyword/fallback hanya bila semantic tidak ada.
        keyword_scored = sorted(
            matching,
            key=lambda hit: _keyword_score(
                str(hit.get("document") or ""),
                dict(hit.get("metadata") or {}),
                question + " " + name,
            ),
            reverse=True,
        )
        semantic = [
            hit for hit in matching if hit.get("retrieval") != "keyword_fallback"
        ]
        chosen = (semantic or keyword_scored)[0]
        selected.append(dict(chosen))
        if len(selected) >= k:
            break
    return selected[:k]


def _retrieve_for_intent(
    intent: str,
    question: str,
    reviews: Sequence[Mapping[str, Any]],
    business_name: str,
    aspect: str = "semua aspek",
    time_range: str = "all",
    evidence_limit: int = 4,
    vector_store: Any | None = None,
) -> RetrievalResult:
    """Retrieval per intent setelah cache; tanpa embedding/LLM untuk intent OOC."""
    items = [dict(review) for review in reviews if review is not None]
    k = max(1, int(evidence_limit))
    query = _retrieval_query(intent, question, business_name, aspect, time_range)
    allowed_names = _known_business_names(items, business_name, vector_store)
    competitor_names = _competitor_names(items, business_name, vector_store)

    retrieval_filter = None if intent == "analisis_kompetitor" else business_name
    search_k = k if intent != "analisis_kompetitor" else max(k, len(allowed_names), 4)
    fallback_reviews: Sequence[Mapping[str, Any]] = items
    if not fallback_reviews:
        try:
            from generative.db import load_dummy_reviews

            fallback_reviews = load_dummy_reviews(source="all")
        except Exception:  # noqa: BLE001 - CSV tidak tersedia; Chroma masih dipakai
            fallback_reviews = []

    result = search_reviews_with_fallback(
        query,
        k=search_k,
        filter_usaha=retrieval_filter,
        vector_store=vector_store,
        fallback_reviews=fallback_reviews,
        aspect=aspect,
        time_range=time_range,
    )

    isolated_items = _isolate_business_hits(
        result.items,
        intent=intent,
        business_name=business_name,
        allowed_names=allowed_names,
        limit=k,
    )
    if not isolated_items and result.embedding_failed:
        result.evidence_source = (
            "keyword_fallback_no_match"
            if result.evidence_source.startswith("keyword_fallback")
            else result.evidence_source
        )
    elif (
        result.items
        and not isolated_items
        and result.evidence_source == "semantic_chroma"
    ):
        result.evidence_source = "no_match"
    elif isolated_items and result.evidence_source in {
        "no_match",
        "keyword_fallback_no_match",
    }:
        result.evidence_source = (
            "keyword_fallback" if result.degraded else "semantic_chroma"
        )

    result.items = isolated_items
    warnings = list(result.warnings)
    if not result.items and not result.embedding_failed:
        result.evidence_source = "no_match"
        if _NO_MATCH_WARNING not in warnings:
            warnings.append(_NO_MATCH_WARNING)
    result.warnings = warnings

    if result.embedding_failed and not result.items:
        quota = result.embedding_quota_exceeded
        retry_after_seconds = result.retry_after_seconds
        if quota:
            raise LLMQuotaExceededError(
                _EMBEDDING_QUOTA_MSG, retry_after_seconds=retry_after_seconds
            )
        if result.embedding_timeout:
            raise LLMError(_EMBEDDING_SLOW_MSG)
        raise LLMError(_EMBEDDING_FAILED_MSG)

    if intent == "analisis_kompetitor":
        result.profiles = _retrieve_competitor_profiles(
            question,
            business_name,
            competitor_names,
            k=max(3, min(len(competitor_names) + 1, k + 1, 8)),
            vector_store=vector_store,
            embedding_failed=result.embedding_failed,
            fallback_reviews=items,
        )
    return result


def _format_evidence(reviews: Sequence[Mapping[str, Any]], limit: int = 8) -> str:
    if not reviews:
        return _EMPTY_EVIDENCE
    lines = []
    for review in reviews[:limit]:
        name = _review_business_name(review)
        metadata = review.get("metadata") or {}
        if not isinstance(metadata, Mapping):
            metadata = {}
        text = _clip_text(_review_text(review), 450)
        if not text:
            continue
        aspek = _aspek(review)
        rating = _review_rating(review)
        raw_aspect_sentiment = review.get(
            "aspek_sentimen",
            metadata.get("aspek_sentimen") if isinstance(metadata, Mapping) else None,
        )
        aspek_sentimen = _aspect_details(raw_aspect_sentiment)
        lines.append(
            "\n".join(
                [
                    f"- usaha: {name or 'tidak diketahui'}",
                    f'  ulasan: "{text}"',
                    f"  sentimen: {_sentiment(review)}",
                    f"  aspek: {', '.join(aspek) or 'umum'}",
                    f"  rating_bintang: {rating if rating is not None else 'tidak diketahui'}",
                    f"  aspek_sentimen: {json.dumps(aspek_sentimen, ensure_ascii=False, sort_keys=True) if aspek_sentimen else 'tidak diketahui'}",
                ]
            )
        )
    return "\n".join(lines) if lines else _EMPTY_EVIDENCE


def _format_business_profiles(profiles: Sequence[Mapping[str, Any]]) -> str:
    if not profiles:
        return ""
    lines = []
    for profile in profiles:
        metadata = profile.get("metadata") or {}
        if not isinstance(metadata, Mapping):
            metadata = {}
        name = (
            metadata.get("name")
            or metadata.get("business_name")
            or profile.get("name")
            or profile.get("business_name")
            or "tidak diketahui"
        )
        document = _clip_text(str(profile.get("document") or "").strip(), 350)
        rating_value = metadata.get("rating")
        if rating_value in (None, ""):
            rating_value = metadata.get("stars")
        rating = "" if rating_value in (None, "") else rating_value
        pros = _clip_text(str(metadata.get("pros") or ""), 300)
        cons = _clip_text(str(metadata.get("cons") or ""), 300)
        dominant_keywords = _clip_text(str(metadata.get("dominant_keywords") or ""), 150)
        lines.append(
            "\n".join(
                [
                    f"- profil_usaha: {name}",
                    f"  profil: {document}",
                    f"  rating_bintang: {rating if rating != '' else 'tidak diketahui'}",
                    f"  pros: {pros or 'tidak diketahui'}",
                    f"  cons: {cons or 'tidak diketahui'}",
                    f"  kata_kunci_dominan: {dominant_keywords or 'tidak diketahui'}",
                ]
            )
        )
    return "\n\nPROFIL KOMPETITOR + BISNIS\n" + "\n".join(lines) if lines else ""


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
                data = json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return {
                    "executiveSummary": raw.strip(),
                    "actionableRecommendations": [],
                }
        else:
            return {"executiveSummary": raw.strip(), "actionableRecommendations": []}
    if not isinstance(data, dict):
        return {"executiveSummary": raw.strip(), "actionableRecommendations": []}
    summary = data.get("executiveSummary") or data.get("executive_summary") or ""
    recs = (
        data.get("actionableRecommendations")
        or data.get("actionable_recommendations")
        or []
    )
    if not isinstance(summary, str):
        summary = str(summary)
    if not isinstance(recs, list):
        recs = [str(recs)]
    recs = [str(r).strip() for r in recs if str(r).strip()]
    return {"executiveSummary": summary.strip(), "actionableRecommendations": recs}


def _compact_per_business(per_business: Mapping[str, dict], limit: int = 8) -> dict:
    """Ambil hanya `limit` bisnis dengan ulasan terbanyak untuk prompt."""
    names = sorted(
        per_business,
        key=lambda n: per_business[n].get("total_reviews", 0),
        reverse=True,
    )
    return {name: per_business[name] for name in names[:limit]}


def _public_evidence(
    reviews: Sequence[Mapping[str, Any]], limit: int = 8
) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for review in reviews[: max(0, int(limit))]:
        document = _review_text(review)
        if not document:
            continue
        metadata = review.get("metadata") or {}
        if not isinstance(metadata, Mapping):
            metadata = {}
        name = _review_business_name(review) or str(metadata.get("business_name") or "")
        rating = _review_rating(review)
        aspek_sentimen = _aspect_details(
            review.get("aspek_sentimen", metadata.get("aspek_sentimen"))
        )
        evidence.append(
            {
                "usaha": name,
                "business_name": name,
                "ulasan": document,
                "document": document,
                "sentimen": _sentiment(review),
                "aspek": _aspek(review),
                "aspek_sentimen": aspek_sentimen,
                "stars": rating,
                "rating_bintang": rating,
                "review_date": review.get("review_date")
                or metadata.get("review_date")
                or "",
                "external_review_id": review.get("external_review_id")
                or metadata.get("external_review_id")
                or review.get("id")
                or "",
            }
        )
    return evidence


def _empty_insight(
    *,
    intent: str,
    business_name: str,
    aspect: str,
    time_range: str,
    statistik: dict | None = None,
    evidence_source: str = "no_match",
    degraded: bool = False,
    warnings: list[str] | None = None,
    retry_after_seconds: float | None = None,
    cached: bool = False,
) -> dict:
    return {
        "executiveSummary": "",
        "actionableRecommendations": [],
        "statistik": statistik or {},
        "cached": cached,
        "intent": intent,
        "business_name": business_name,
        "aspect": aspect,
        "time_range": time_range,
        "evidence": [],
        "evidence_source": evidence_source,
        "degraded": degraded,
        "warnings": warnings or [],
        "retry_after_seconds": retry_after_seconds,
        "fallback_used": False,
        "fallback_provider": None,
        "fallback_attempted": False,
    }


def generate_insight(
    intent: str,
    question: str,
    reviews: Iterable[Mapping[str, Any]],
    business_name: str = "Lintang Bakso",
    aspect: str = "semua aspek",
    time_range: str = "all",
    llm_client: LLMClient | None = None,
    transport=None,
    evidence_limit: int = 4,
    cache: ResponseCache | None = None,
    vector_store=None,
) -> dict:
    """Retrieval + prompt terstruktur + LLM untuk 4 intent.

    Cache diperiksa sebelum query embedding. `di_luar_konteks` ditolak sopan tanpa
    embedding/LLM. Bukti yang dikirim adalah retrieval relevan, bukan arbitrary rows.
    """
    if not isinstance(question, str):
        raise LLMInvalidInputError("Pertanyaan/prompt harus berupa teks.")
    if not question.strip():
        raise LLMInvalidInputError("Pertanyaan tidak boleh kosong.")
    if intent not in VALID_INTENTS:
        raise LLMInvalidInputError(
            "Intent tidak dikenal. Pilih: " + ", ".join(VALID_INTENTS)
        )

    items = [dict(r) for r in reviews if r is not None]
    stats = compute_statistics(items)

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

    if intent == DI_LUAR_KONTEKS:
        out_of_context = _empty_insight(
            intent=DI_LUAR_KONTEKS,
            business_name=business_name,
            aspect=aspect,
            time_range=time_range,
            statistik=stats,
            evidence_source="not_applicable",
            cached=False,
        ) | {
            "executiveSummary": _DI_LUAR_KONTEKS_ANSWER,
            "actionableRecommendations": [],
        }
        if cache is not None and cache_key is not None:
            cache.set(cache_key, out_of_context)
        return out_of_context

    prompt_stats = {k: v for k, v in stats.items() if k != "per_business"}
    if intent == "analisis_kompetitor":
        prompt_stats["per_business"] = _compact_per_business(
            stats.get("per_business", {}), limit=5
        )

    retrieval_result = _retrieve_for_intent(
        intent=intent,
        question=question,
        reviews=items,
        business_name=business_name,
        aspect=aspect,
        time_range=time_range,
        evidence_limit=max(1, int(evidence_limit)),
        vector_store=vector_store,
    )

    evidence_source = _retrieval_source(retrieval_result)
    warnings = list(retrieval_result.warnings)

    client = llm_client or LLMClient(transport=transport)
    evidence_items = list(retrieval_result.items)
    profiles = list(getattr(retrieval_result, "profiles", []) or [])

    def _render_prompt(items: list, profs: list, stats: Mapping[str, Any]) -> str:
        ev_text = _format_evidence(items, limit=max(1, int(evidence_limit)))
        if intent == "analisis_kompetitor":
            ev_text = ev_text + _format_business_profiles(profs)
        if not items:
            ev_text = _EMPTY_EVIDENCE + _format_business_profiles(profs)
        ctx = {
            "question": question,
            "business_name": business_name,
            "aspect": aspect,
            "time_range": time_range,
            "statistik": json.dumps(stats, ensure_ascii=False),
            "evidence": ev_text,
        }
        return render(intent, ctx) + _OUTPUT_JSON

    prompt = _render_prompt(evidence_items, profiles, prompt_stats)
    # Prompt rakitan (template + statistik + bukti + profil) harus muat di
    # batas LLMClient; kurangi profil/bukti dari belakang bila melebihi.
    max_prompt_chars = int(getattr(client, "max_prompt_chars", 8000) or 8000)
    while len(prompt) > max_prompt_chars and (profiles or evidence_items):
        if profiles:
            profiles = profiles[:-1]
        else:
            evidence_items = evidence_items[:-1]
        prompt = _render_prompt(evidence_items, profiles, prompt_stats)
    if len(prompt) > max_prompt_chars and "per_business" in prompt_stats:
        prompt_stats = {k: v for k, v in prompt_stats.items() if k != "per_business"}
        prompt = _render_prompt(evidence_items, profiles, prompt_stats)
    raw = client.generate(prompt)
    insight = _parse_insight(raw)

    retry_after_seconds = retrieval_result.retry_after_seconds
    if retry_after_seconds is None:
        retry_after_seconds = getattr(client, "last_retry_after_seconds", None)

    insight.update(
        {
            "statistik": stats,
            "cached": False,
            "intent": intent,
            "business_name": business_name,
            "aspect": aspect,
            "time_range": time_range,
            "evidence": _public_evidence(
                retrieval_result.items, limit=max(1, int(evidence_limit))
            ),
            "evidence_source": evidence_source,
            "degraded": bool(retrieval_result.degraded),
            "warnings": warnings,
            "retry_after_seconds": retry_after_seconds,
            "fallback_used": bool(getattr(client, "fallback_used", False)),
            "fallback_provider": getattr(client, "fallback_provider", None),
            "fallback_attempted": bool(getattr(client, "fallback_attempted", False)),
        }
    )
    if not insight["evidence"]:
        warnings = insight["warnings"]
        if isinstance(warnings, list) and _NO_MATCH_WARNING not in warnings:
            warnings.append(_NO_MATCH_WARNING)
    if cache is not None and cache_key is not None:
        cache.set(cache_key, insight)
    return insight
