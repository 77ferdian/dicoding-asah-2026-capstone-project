"""Vector store ChromaDB untuk RAG Lintang Bakso.

Embedding production: Gemini `gemini-embedding-001`, 768 dimensi, query/document
task type terpisah, vector L2-normalized. Collection versioned terpisah dari
collection lokal 384-dimensional lama. Tidak ada model embedding lokal.
Sumber awal memakai CSV `gen-ai/datasets/` bila DB belum tersedia; ingestion
kompatibel dengan `staging.reviews_cleaned`, `staging.businesses`, dan
`analytics.competitor_ai_summaries` dari pipeline Medallion.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from chromadb.api.types import IncludeEnum

from generative.db import MAIN_BUSINESS_NAMES, load_dummy_reviews
from generative.embeddings import gemini_document_embedding, gemini_query_embedding
from generative.errors import EmbeddingQuotaExceededError, EmbeddingTimeoutError

EmbeddingFn = Callable[[list[str]], list[list[float]]]

BASE_DIR = Path(__file__).resolve().parent.parent
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 768
REVIEWS_COLLECTION = "reviews_gemini001_768"
BUSINESS_PROFILES_COLLECTION = "business_profiles_gemini001_768"
ASPECTS = ("rasa", "harga", "pelayanan", "tempat")
DEFAULT_CHROMA_PATH = "./chroma_db"

_default_store: VectorStore | None = None


def _slug(text: str) -> str:
    digest = hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:24]
    return digest or "tidak-diketahui"


def _clean_metadata(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        return str(value)


def _scalar_metadata(
    metadata: Mapping[str, Any],
) -> dict[str, str | int | float | bool]:
    """ChromaDB metadata hanya menerima scalar; serialisasi list/dict ke JSON."""
    cleaned: dict[str, str | int | float | bool] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, (bool, int, float, str)):
            cleaned[str(key)] = value
        else:
            cleaned[str(key)] = _clean_metadata(value)
    return cleaned


def _parse_timestamp(raw: Any) -> int | None:
    """Parse tanggal review ke epoch detik; kembalikan None bila tidak valid."""
    if raw in (None, ""):
        return None
    try:
        if isinstance(raw, (int, float)):
            return int(raw)
        text = str(raw).strip()
        if not text:
            return None
        if re.fullmatch(r"\d+(\.\d+)?", text):
            return int(float(text))
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return int(dt.timestamp())
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _review_ts(review: Mapping[str, Any]) -> int | None:
    for key in (
        "review_ts",
        "review_date_iso",
        "review_date",
        "published_at",
        "date",
        "review_date",
        "created_at",
    ):
        parsed = _parse_timestamp(review.get(key))
        if parsed is not None:
            return parsed
    return None


def _review_text(review: Mapping[str, Any]) -> str:
    for key in ("document", "clean_text", "review", "review_text", "original_text"):
        text = str(review.get(key) or "").strip()
        if text:
            return text
    return ""


def _review_name(review: Mapping[str, Any]) -> str:
    return str(
        review.get("business_name")
        or review.get("place_name")
        or review.get("name")
        or "tidak diketahui"
    ).strip()


def _review_id(review: Mapping[str, Any], document: str) -> str:
    raw = (
        review.get("external_review_id")
        or review.get("review_id")
        or review.get("reviewId")
        or review.get("id")
    )
    if raw not in (None, ""):
        return str(raw)
    name = _review_name(review)
    review_date = str(review.get("review_date") or review.get("date") or "")
    return "csv-" + _slug(f"{name}|{review_date}|{document}")


def _is_main(name: str, value: Any = None) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip():
        return value.strip().lower() in {"true", "1", "yes", "ya"}
    return name.strip().lower() in MAIN_BUSINESS_NAMES


def _stars(review: Mapping[str, Any]) -> float:
    raw: Any = 0
    for key in ("rating_bintang", "stars", "rating", "review_rating"):
        value = review.get(key)
        if value in (None, ""):
            continue
        raw = value
        break
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def _aspect_sentiment(review: Mapping[str, Any]) -> str:
    raw = review.get("aspek_sentimen") or review.get("aspect_sentiment")
    if raw not in (None, ""):
        return _clean_metadata(raw)
    aspects: dict[str, str] = {}
    for aspect in ASPECTS:
        value = str(review.get(aspect) or "").strip().lower()
        if value in {"positif", "positive", "pos", "+"}:
            aspects[aspect] = "positive"
        elif value in {"negatif", "negative", "neg", "-"}:
            aspects[aspect] = "negative"
        elif value in {"not_mentioned", "uncertain", "neutral"}:
            aspects[aspect] = value
    return json.dumps(aspects, ensure_ascii=False, sort_keys=True) if aspects else ""


def _aspects_present(review: Mapping[str, Any]) -> list[str]:
    """Daftar aspek yang benar-benar disebut (sentimen positif/negatif)."""
    details: Mapping[str, Any] = {}
    raw = review.get("aspek_sentimen") or review.get("aspect_sentiment")
    if raw:
        decoded = raw
        if isinstance(raw, str):
            try:
                decoded = json.loads(raw)
            except json.JSONDecodeError:
                decoded = {}
        if isinstance(decoded, Mapping):
            details = decoded
    found: set[str] = set()
    for aspect in ASPECTS:
        value = details.get(aspect)
        if value in (None, ""):
            value = review.get(aspect)
        normalized = str(value or "").strip().lower()
        if normalized in {
            "positif",
            "positive",
            "pos",
            "+",
            "negatif",
            "negative",
            "neg",
            "-",
        }:
            found.add(aspect)
    return sorted(found)


def _review_metadata(
    review: Mapping[str, Any], document: str
) -> dict[str, str | int | float | bool]:
    name = _review_name(review)
    business_id = review.get("business_id") or review.get("place_id") or _slug(name)
    review_ts = _review_ts(review)
    metadata = {
        "business_id": business_id,
        "business_name": name,
        "name": name,
        "is_main": _is_main(name, review.get("is_main")),
        "stars": _stars(review),
        "review_date": str(
            review.get("review_date")
            or review.get("published_at")
            or review.get("date")
            or review.get("created_at")
            or ""
        ),
        "review_ts": review_ts,
        "aspects_present": _aspects_present(review),
        "aspek_sentimen": _aspect_sentiment(review),
        "rating_bintang": _stars(review),
        "external_review_id": str(
            review.get("external_review_id")
            or review.get("review_id")
            or review.get("reviewId")
            or _review_id(review, document)
        ),
        "place_id": review.get("place_id") or "",
        "address": review.get("address") or "",
    }
    return _scalar_metadata(metadata)


def _metadata_aspects(metadata: Mapping[str, Any]) -> set[str]:
    """Ekstrak daftar aspek dari metadata, termasuk field lama."""
    found = set(_aspects_present(metadata))
    raw_present = metadata.get("aspects_present")
    if raw_present:
        decoded = raw_present
        if isinstance(raw_present, str):
            try:
                decoded = json.loads(raw_present)
            except json.JSONDecodeError:
                decoded = raw_present
        if isinstance(decoded, (list, tuple, set)):
            found.update(str(value).strip().lower() for value in decoded)
        elif isinstance(decoded, Mapping):
            for aspect, value in decoded.items():
                normalized = str(value).strip().lower()
                if normalized in {
                    "positif",
                    "positive",
                    "pos",
                    "+",
                    "negatif",
                    "negative",
                    "neg",
                    "-",
                }:
                    found.add(str(aspect).strip().lower())
    return {aspect for aspect in found if aspect}


_TIME_RANGE_DAYS = {
    "last_week": 7,
    "last_month": 30,
    "last_year": 365,
}
_ALL_TIME_VALUES = {"", "all", "semua", "none"}


def _has_selected_aspect(aspect: str | None) -> bool:
    if aspect is None:
        return False
    return str(aspect).strip().lower() not in {
        "",
        "all",
        "semua",
        "semua aspek",
        "semua_aspek",
        "umum",
        "none",
        "tidak ada",
    }


def _time_range_days(time_range: str | None) -> int | None:
    if time_range is None:
        return None
    normalized = str(time_range).strip().lower()
    if normalized in _ALL_TIME_VALUES:
        return None
    return _TIME_RANGE_DAYS.get(normalized)


def _now_ts(clock: Any = None) -> float:
    if clock is None:
        return datetime.now(UTC).timestamp()
    value = clock() if callable(clock) else clock
    if isinstance(value, datetime):
        dt = value
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.timestamp()
    return float(value)


def _time_cutoff(time_range: str | None, clock: Any = None) -> int | None:
    days = _time_range_days(time_range)
    if days is None:
        return None
    return int(_now_ts(clock)) - days * 86400


def _metadata_timestamp(metadata: Mapping[str, Any]) -> int | None:
    for key in ("review_ts", "review_date_iso", "review_date", "published_at", "date"):
        parsed = _parse_timestamp(metadata.get(key))
        if parsed is not None:
            return parsed
    return None


def _matches_filters(
    metadata: Mapping[str, Any],
    *,
    aspect: str | None = None,
    time_range: str | None = "all",
    clock: Any = None,
) -> bool:
    if _has_selected_aspect(aspect):
        target = str(aspect).strip().lower()
        if target not in _metadata_aspects(metadata):
            return False
    cutoff = _time_cutoff(time_range, clock)
    if cutoff is None:
        return True
    timestamp = _metadata_timestamp(metadata)
    if timestamp is None:
        # Data lama tanpa tanggal: jangan dibuang, hanya lewati filter.
        return True
    return timestamp >= cutoff


def _filter_hits(
    hits: Iterable[Mapping[str, Any]],
    *,
    filter_usaha: str | None = None,
    aspect: str | None = None,
    time_range: str | None = "all",
    clock: Any = None,
) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for hit in hits:
        metadata = hit.get("metadata") or {}
        if filter_usaha:
            name = str(
                metadata.get("business_name")
                or metadata.get("name")
                or metadata.get("place_name")
                or ""
            )
            if not _name_matches(name, filter_usaha):
                continue
        if not _matches_filters(
            metadata, aspect=aspect, time_range=time_range, clock=clock
        ):
            continue
        filtered.append(dict(hit))
    return filtered


def _join_list(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, Iterable):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    return str(value)


def _profile_rating(profile: Mapping[str, Any]) -> Any:
    for key in ("rating", "aggregate_rating", "stars"):
        value = profile.get(key)
        if value not in (None, ""):
            return value
    return ""


def _profile_document(profile: Mapping[str, Any], name: str) -> str:
    rating = _profile_rating(profile)
    parts = [
        name,
        str(profile.get("address") or "").strip(),
        f"Rating agregat: {rating}" if rating not in (None, "") else "",
        "Kelebihan: " + _join_list(profile.get("pros"))
        if _join_list(profile.get("pros"))
        else "",
        "Kekurangan: " + _join_list(profile.get("cons"))
        if _join_list(profile.get("cons"))
        else "",
        "Kata kunci: " + _join_list(profile.get("dominant_keywords"))
        if _join_list(profile.get("dominant_keywords"))
        else "",
        str(profile.get("summary") or profile.get("summary_text") or "").strip(),
    ]
    return "\n".join(part for part in parts if part).strip() or name


def _profile_metadata(
    profile: Mapping[str, Any], name: str
) -> dict[str, str | int | float | bool]:
    business_id = profile.get("business_id") or profile.get("place_id") or _slug(name)
    rating = _profile_rating(profile)
    rating_value: float | str
    if rating in (None, ""):
        rating_value = ""
    else:
        try:
            rating_value = float(rating)
        except (TypeError, ValueError):
            rating_value = str(rating)
    metadata = {
        "business_id": business_id,
        "name": name,
        "business_name": name,
        "is_main": _is_main(name, profile.get("is_main")),
        "place_id": profile.get("place_id") or "",
        "address": profile.get("address") or "",
        "rating": rating_value,
        "pros": profile.get("pros") or [],
        "cons": profile.get("cons") or [],
        "dominant_keywords": profile.get("dominant_keywords") or [],
    }
    return _scalar_metadata(metadata)


def _profile_id(profile: Mapping[str, Any], name: str) -> str:
    raw = profile.get("business_id") or profile.get("place_id") or _slug(name)
    return "business-" + _slug(str(raw))


def _profiles_from_reviews(
    reviews: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for review in reviews:
        name = _review_name(review)
        groups.setdefault(name, []).append(review)

    profiles: list[dict[str, Any]] = []
    for name, items in sorted(groups.items()):
        ratings = [_stars(item) for item in items if _stars(item) > 0]
        profiles.append(
            {
                "business_id": items[0].get("business_id") or _slug(name),
                "name": name,
                "place_id": items[0].get("place_id") or "",
                "is_main": _is_main(name, items[0].get("is_main")),
                "rating": round(sum(ratings) / len(ratings), 2) if ratings else 0,
            }
        )
    return profiles


def _name_aliases(name: str) -> set[str]:
    normalized = re.sub(r"\s+", " ", name.strip().lower())
    aliases = {normalized}
    if normalized.startswith("bakso "):
        aliases.add(normalized[len("bakso ") :])
    if normalized.endswith(" bakso"):
        aliases.add(normalized[: -len(" bakso")])

    lintang_aliases = {"lintang", "lintang bakso", "bakso lintang"}
    if aliases & lintang_aliases:
        aliases.update(lintang_aliases)
    mas_roy_aliases = {"mas roy", "bakso mas roy"}
    if aliases & mas_roy_aliases:
        aliases.update(mas_roy_aliases)
    return {alias for alias in aliases if alias}


def _name_matches(name: str, filter_usaha: str) -> bool:
    needle = re.sub(r"\s+", " ", filter_usaha.strip().lower())
    if not needle:
        return True
    return bool(_name_aliases(name) & _name_aliases(needle))


def _format_results(results: Mapping[str, Any]) -> list[dict[str, Any]]:
    ids = (results.get("ids") or [[]])[0] or []
    documents = (results.get("documents") or [[]])[0] or []
    metadatas = (results.get("metadatas") or [[]])[0] or []
    distances = (results.get("distances") or [[]])[0] or []
    hits: list[dict[str, Any]] = []
    for index, doc_id in enumerate(ids):
        metadata = (
            metadatas[index] if index < len(metadatas) and metadatas[index] else {}
        )
        hits.append(
            {
                "id": str(doc_id),
                "document": documents[index]
                if index < len(documents) and documents[index] is not None
                else "",
                "metadata": dict(metadata),
                "distance": distances[index] if index < len(distances) else None,
            }
        )
    return hits


class VectorStore:
    """Wrapper tipis ChromaDB; `embedding_fn` dapat disuntikkan untuk test."""

    def __init__(
        self,
        client_path: str | Path | None = None,
        embedding_fn: EmbeddingFn | None = None,
        client: Any | None = None,
        document_embedding_fn: EmbeddingFn | None = None,
        query_embedding_fn: EmbeddingFn | None = None,
        reviews_collection_name: str | None = None,
        business_profiles_collection_name: str | None = None,
    ):
        if client is None:
            try:
                import chromadb
            except (
                ImportError
            ) as exc:  # pragma: no cover - dependency opsional saat test mock
                raise RuntimeError(
                    "Paket `chromadb` belum terpasang. Instal requirements ChromaDB."
                ) from exc
            persist_path = Path(
                client_path or os.getenv("CHROMA_PATH") or DEFAULT_CHROMA_PATH
            )
            persist_path.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(persist_path))
        self.client = client
        # `embedding_fn` lama mengisi keduanya; fn khusus menang jika diberi.
        self.embedding_fn: EmbeddingFn = (
            embedding_fn or document_embedding_fn or gemini_document_embedding
        )
        self.document_embedding_fn: EmbeddingFn = (
            document_embedding_fn or embedding_fn or gemini_document_embedding
        )
        self.query_embedding_fn: EmbeddingFn = (
            query_embedding_fn or embedding_fn or gemini_query_embedding
        )
        self.reviews_collection = self.client.get_or_create_collection(
            name=(
                reviews_collection_name
                or os.getenv("CHROMA_REVIEWS_COLLECTION")
                or REVIEWS_COLLECTION
            ),
            embedding_function=None,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": EMBEDDING_MODEL,
                "embedding_dimension": EMBEDDING_DIMENSION,
                "embedding_task": "RETRIEVAL_DOCUMENT+RETRIEVAL_QUERY",
                "collection_version": "gemini001_768_v1",
            },
        )
        self.business_profiles_collection = self.client.get_or_create_collection(
            name=(
                business_profiles_collection_name
                or os.getenv("CHROMA_BUSINESS_PROFILES_COLLECTION")
                or BUSINESS_PROFILES_COLLECTION
            ),
            embedding_function=None,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": EMBEDDING_MODEL,
                "embedding_dimension": EMBEDDING_DIMENSION,
                "embedding_task": "RETRIEVAL_DOCUMENT+RETRIEVAL_QUERY",
                "collection_version": "gemini001_768_v1",
            },
        )

    def _embeddings(
        self, documents: list[str], *, query: bool = False
    ) -> list[list[float]]:
        embedding_fn = self.query_embedding_fn if query else self.document_embedding_fn
        embeddings = embedding_fn(documents)
        if len(embeddings) != len(documents):
            raise ValueError(
                "embedding_fn harus mengembalikan satu vektor per dokumen."
            )
        return embeddings

    def ingest_reviews(self, reviews: Iterable[Mapping[str, Any]]) -> int:
        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[Mapping[str, str | int | float | bool]] = []
        for review in reviews:
            document = _review_text(review)
            if not document:
                continue
            ids.append(_review_id(review, document))
            documents.append(document)
            metadatas.append(_review_metadata(review, document))
        if not documents:
            return 0
        self.reviews_collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=cast(Any, self._embeddings(documents)),
            metadatas=metadatas,
        )
        return len(documents)

    def ingest_business_profiles(self, profiles: Iterable[Mapping[str, Any]]) -> int:
        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[Mapping[str, str | int | float | bool]] = []
        for profile in profiles:
            name = str(
                profile.get("name")
                or profile.get("business_name")
                or profile.get("place_name")
                or ""
            ).strip()
            if not name:
                continue
            document = _profile_document(profile, name)
            ids.append(_profile_id(profile, name))
            documents.append(document)
            metadatas.append(_profile_metadata(profile, name))
        if not documents:
            return 0
        self.business_profiles_collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=cast(Any, self._embeddings(documents)),
            metadatas=metadatas,
        )
        return len(documents)

    def search_reviews(
        self,
        query: str,
        k: int = 5,
        filter_usaha: str | None = None,
        aspect: str | None = None,
        time_range: str | None = "all",
        clock: Any = None,
    ) -> list[dict[str, Any]]:
        query = query.strip()
        if not query:
            return []
        k = max(1, int(k))
        collection = self.reviews_collection
        total = collection.count()
        if total == 0:
            return []
        n_results = total if (
            filter_usaha or _has_selected_aspect(aspect) or _time_range_days(time_range) is not None
        ) else min(k, total)
        query_embedding = self._embeddings([query], query=True)[0]
        results = collection.query(
            query_embeddings=cast(Any, [query_embedding]),
            n_results=n_results,
            include=[
                IncludeEnum.documents,
                IncludeEnum.metadatas,
                IncludeEnum.distances,
            ],
        )
        hits = _format_results(results)
        filtered = _filter_hits(
            hits,
            filter_usaha=filter_usaha,
            aspect=aspect,
            time_range=time_range,
            clock=clock,
        )
        return filtered[:k]

    def search_business_profiles(
        self, query: str, k: int = 3, filter_usaha: str | None = None
    ) -> list[dict[str, Any]]:
        query = query.strip()
        if not query:
            return []
        k = max(1, int(k))
        collection = self.business_profiles_collection
        total = collection.count()
        if total == 0:
            return []
        n_results = total if filter_usaha else min(k, total)
        query_embedding = self._embeddings([query], query=True)[0]
        results = collection.query(
            query_embeddings=cast(Any, [query_embedding]),
            n_results=n_results,
            include=[
                IncludeEnum.documents,
                IncludeEnum.metadatas,
                IncludeEnum.distances,
            ],
        )
        hits = _format_results(results)
        if filter_usaha:
            hits = [
                hit
                for hit in hits
                if _name_matches(
                    str(
                        hit["metadata"].get("name")
                        or hit["metadata"].get("business_name")
                        or ""
                    ),
                    filter_usaha,
                )
            ]
        return hits[:k]


@dataclass
class RetrievalResult:
    items: list[dict[str, Any]] = field(default_factory=list)
    evidence_source: str = "semantic_chroma"
    degraded: bool = False
    warnings: list[str] = field(default_factory=list)
    retry_after_seconds: float | None = None
    embedding_failed: bool = False
    embedding_quota_exceeded: bool = False
    embedding_timeout: bool = False
    profiles: list[dict[str, Any]] = field(default_factory=list)


_KEYWORD_STOPWORDS = {
    "apa",
    "apakah",
    "bagaimana",
    "berapa",
    "dan",
    "di",
    "dari",
    "dengan",
    "yang",
    "untuk",
    "saya",
    "kamu",
    "ini",
    "itu",
    "pada",
    "atau",
    "soal",
    "tentang",
    "kompetitor",
    "lintang",
    "bakso",
}


def _query_tokens(query: str) -> list[str]:
    tokens = re.findall(r"\w+", query.lower(), flags=re.UNICODE)
    return [
        token for token in tokens if len(token) > 1 and token not in _KEYWORD_STOPWORDS
    ]


def _keyword_score(document: str, metadata: Mapping[str, Any], query: str) -> int:
    tokens = _query_tokens(query)
    if not tokens:
        return 0
    metadata_text = " ".join(str(value) for value in metadata.values())
    haystack = f"{document} {metadata_text}".lower()
    score = sum(1 for token in tokens if token in haystack)
    if query.strip().lower() in haystack:
        score += len(tokens)
    return score


def _candidate(
    *, doc_id: Any, document: Any, metadata: Any, query: str
) -> tuple[int, dict[str, Any]]:
    clean_document = str(document or "").strip()
    clean_metadata = dict(metadata or {})
    hit = {
        "id": str(doc_id or ""),
        "document": clean_document,
        "metadata": clean_metadata,
        "distance": None,
    }
    return _keyword_score(clean_document, clean_metadata, query), hit


def _chroma_keyword_candidates(
    collection: Any, query: str
) -> list[tuple[int, dict[str, Any]]]:
    try:
        raw = collection.get(include=["documents", "metadatas"])
    except Exception:  # noqa: BLE001 - fallback tetap boleh memakai CSV
        return []
    ids = raw.get("ids") or []
    documents = raw.get("documents") or []
    metadatas = raw.get("metadatas") or []
    candidates: list[tuple[int, dict[str, Any]]] = []
    for index, doc_id in enumerate(ids):
        document = documents[index] if index < len(documents) else ""
        metadata = metadatas[index] if index < len(metadatas) else {}
        candidates.append(
            _candidate(doc_id=doc_id, document=document, metadata=metadata, query=query)
        )
    return candidates


def _provided_keyword_candidates(
    reviews: Iterable[Mapping[str, Any]], query: str
) -> list[tuple[int, dict[str, Any]]]:
    candidates: list[tuple[int, dict[str, Any]]] = []
    for review in reviews:
        document = _review_text(review)
        if not document:
            continue
        candidates.append(
            _candidate(
                doc_id=_review_id(review, document),
                document=document,
                metadata=_review_metadata(review, document),
                query=query,
            )
        )
    return candidates


def _hit_business_name(hit: Mapping[str, Any]) -> str:
    metadata = hit.get("metadata") or {}
    if not isinstance(metadata, Mapping):
        return ""
    return str(
        metadata.get("business_name")
        or metadata.get("name")
        or metadata.get("place_name")
        or ""
    )


def keyword_search_reviews(
    query: str,
    *,
    k: int = 5,
    filter_usaha: str | None = None,
    collection: Any | None = None,
    fallback_reviews: Iterable[Mapping[str, Any]] | None = None,
    aspect: str | None = None,
    time_range: str | None = "all",
    clock: Any = None,
) -> list[dict[str, Any]]:
    """Pencarian kata kunci deterministik pada Chroma + source tersedia."""
    query = query.strip()
    if not query:
        return []
    k = max(1, int(k))
    candidates: list[tuple[int, dict[str, Any]]] = []
    if collection is not None:
        candidates.extend(_chroma_keyword_candidates(collection, query))
    if fallback_reviews is not None:
        candidates.extend(_provided_keyword_candidates(fallback_reviews, query))
    candidates.sort(key=lambda item: item[0], reverse=True)
    positive = [hit for score, hit in candidates if score > 0]
    if not positive:
        return []
    filtered = _filter_hits(
        positive,
        filter_usaha=filter_usaha,
        aspect=aspect,
        time_range=time_range,
        clock=clock,
    )
    for hit in filtered:
        hit["retrieval"] = "keyword_fallback"
    return filtered[:k]


def search_reviews_with_fallback(
    query: str,
    k: int = 5,
    filter_usaha: str | None = None,
    vector_store: VectorStore | None = None,
    fallback_reviews: Iterable[Mapping[str, Any]] | None = None,
    aspect: str | None = None,
    time_range: str | None = "all",
    clock: Any = None,
) -> RetrievalResult:
    """Semantic query + keyword `degraded` bila embedding query gagal."""
    query = query.strip()
    if not query:
        return RetrievalResult(evidence_source="no_match")
    store = vector_store or get_vector_store()
    k = max(1, int(k))
    try:
        items = store.search_reviews(
            query,
            k=k,
            filter_usaha=filter_usaha,
            aspect=aspect,
            time_range=time_range,
            clock=clock,
        )
        return RetrievalResult(
            items=items,
            evidence_source="semantic_chroma" if items else "no_match",
        )
    except Exception as exc:  # noqa: BLE001 - query gagal => scan kata kunci aman
        quota = isinstance(exc, EmbeddingQuotaExceededError)
        retry_after = getattr(exc, "retry_after_seconds", None)
        slow = isinstance(exc, EmbeddingTimeoutError)
        if quota:
            reason = "Kuota embedding semantic habis"
        elif slow:
            reason = "Embedding semantic terlambat"
        else:
            reason = "Embedding semantic tidak tersedia"
        items = keyword_search_reviews(
            query,
            k=k,
            filter_usaha=filter_usaha,
            collection=store.reviews_collection,
            fallback_reviews=fallback_reviews,
            aspect=aspect,
            time_range=time_range,
            clock=clock,
        )
        return RetrievalResult(
            items=items,
            evidence_source=(
                "keyword_fallback" if items else "keyword_fallback_no_match"
            ),
            degraded=True,
            warnings=[
                (
                    f"{reason}; memakai pencarian kata kunci. "
                    "Hasil mungkin kurang relevan atau kurang lengkap."
                )
            ],
            retry_after_seconds=retry_after,
            embedding_failed=True,
            embedding_quota_exceeded=quota,
            embedding_timeout=slow,
        )


def get_vector_store() -> VectorStore:
    global _default_store
    if _default_store is None:
        _default_store = VectorStore()
    return _default_store


def _load_dummy_reviews(
    limit: int | None = None, datasets_dir: Path | str | None = None
) -> list[dict]:
    reviews = load_dummy_reviews(
        source="all", datasets_dir=Path(datasets_dir) if datasets_dir else None
    )
    if limit is not None:
        return reviews[: max(0, int(limit))]
    return reviews


def ingest_reviews(
    limit: int | None = None,
    reviews: Iterable[Mapping[str, Any]] | None = None,
    vector_store: VectorStore | None = None,
    datasets_dir: Path | str | None = None,
) -> int:
    """Ingest ulasan ke ChromaDB; fallback CSV `gen-ai/datasets/` bila `reviews` kosong."""
    items = (
        [dict(review) for review in reviews]
        if reviews is not None
        else _load_dummy_reviews(limit, datasets_dir)
    )
    if reviews is not None and limit is not None:
        items = items[: max(0, int(limit))]
    if not items:
        return 0
    store = vector_store or get_vector_store()
    return store.ingest_reviews(items)


def ingest_business_profiles(
    profiles: Iterable[Mapping[str, Any]] | None = None,
    vector_store: VectorStore | None = None,
    reviews: Iterable[Mapping[str, Any]] | None = None,
    datasets_dir: Path | str | None = None,
) -> int:
    """Ingest profil bisnis + ringkasan `analytics.competitor_ai_summaries` bila disediakan."""
    if profiles is None:
        source_reviews = (
            [dict(review) for review in reviews]
            if reviews is not None
            else _load_dummy_reviews(datasets_dir=datasets_dir)
        )
        profiles_to_ingest = _profiles_from_reviews(source_reviews)
    else:
        profiles_to_ingest = [dict(profile) for profile in profiles]
    if not profiles_to_ingest:
        return 0
    store = vector_store or get_vector_store()
    return store.ingest_business_profiles(profiles_to_ingest)


def search_reviews(
    query: str,
    k: int = 5,
    filter_usaha: str | None = None,
    vector_store: VectorStore | None = None,
    aspect: str | None = None,
    time_range: str | None = "all",
    clock: Any = None,
) -> list[dict[str, Any]]:
    return (vector_store or get_vector_store()).search_reviews(
        query,
        k=k,
        filter_usaha=filter_usaha,
        aspect=aspect,
        time_range=time_range,
        clock=clock,
    )


def search_business_profiles(
    query: str,
    k: int = 3,
    filter_usaha: str | None = None,
    vector_store: VectorStore | None = None,
) -> list[dict[str, Any]]:
    return (vector_store or get_vector_store()).search_business_profiles(
        query, k=k, filter_usaha=filter_usaha
    )
