"""Embedding Gemini `gemini-embedding-001`, 768 dimensi, untuk Chroma RAG.

Tidak ada model embedding lokal. API key hanya dibaca dari `GEMINI_API_KEY`,
tidak pernah dicetak. Vector output L2-normalized.
"""

from __future__ import annotations

import logging
import math
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any, cast

from dotenv import load_dotenv

from generative.errors import (
    EmbeddingError,
    EmbeddingInvalidInputError,
    EmbeddingNotConfiguredError,
    EmbeddingQuotaExceededError,
    EmbeddingTimeoutError,
)
from generative.quota import (
    QuotaNotifier,
    extract_retry_after_seconds,
    get_quota_notifier,
    is_quota_error,
)

logger = logging.getLogger("gen-ai-api")

GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIMENSION = 768
DEFAULT_EMBEDDING_BATCH_SIZE = 32
DEFAULT_EMBEDDING_TIMEOUT_SECONDS = 10.0
RETRIEVAL_DOCUMENT = "RETRIEVAL_DOCUMENT"
RETRIEVAL_QUERY = "RETRIEVAL_QUERY"

_API_KEY_MARKERS = (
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
    "permission denied",
)
_INVALID_INPUT_MARKERS = (
    "invalid argument",
    "invalid input",
    "input too long",
    "too long",
    "token limit",
    "maximum tokens",
    "max tokens",
    "payload too large",
    "unsupported language",
)

_load_dotenv_done = False


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= minimum else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    if not math.isfinite(value) or value <= 0:
        return default
    return value


def _normalize(vector: list[float]) -> list[float]:
    if len(vector) == 0:
        raise EmbeddingError("Gemini mengembalikan vector embedding kosong.")
    if any(not math.isfinite(value) for value in vector):
        raise EmbeddingError("Gemini mengembalikan vector embedding tidak valid.")
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0 or not math.isfinite(norm):
        raise EmbeddingError("Gemini mengembalikan vector embedding nol.")
    return [value / norm for value in vector]


def _map_provider_error(exc: Exception) -> EmbeddingError:
    text = f"{type(exc).__name__} {exc}".lower()
    if is_quota_error(exc):
        return EmbeddingQuotaExceededError(
            "Kuota embedding Gemini habis saat ini, coba lagi nanti.",
            retry_after_seconds=extract_retry_after_seconds(exc),
        )
    if any(marker in text for marker in _API_KEY_MARKERS):
        return EmbeddingNotConfiguredError(
            "API key Gemini tidak valid. Periksa kunci di `.env`, jangan commit kunci."
        )
    if isinstance(exc, (TimeoutError, FuturesTimeout)) or any(
        marker in text for marker in ("timeout", "timed out", "deadline")
    ):
        return EmbeddingTimeoutError(
            "Embedding Gemini tidak merespons dalam batas waktu. Coba lagi nanti."
        )
    if isinstance(exc, (TypeError, ValueError)) or any(
        marker in text for marker in _INVALID_INPUT_MARKERS
    ):
        return EmbeddingInvalidInputError(
            "Input embedding tidak valid atau terlalu panjang. Periksa teks dan coba lagi."
        )
    return EmbeddingError("Gagal membuat embedding Gemini. Silakan coba lagi nanti.")


class GeminiEmbeddingClient:
    """Provider embedding Gemini dengan injection-friendly constructor."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        dimension: int | None = None,
        batch_size: int | None = None,
        timeout: float | None = None,
        notifier: QuotaNotifier | None = None,
        load_env: bool = True,
    ) -> None:
        global _load_dotenv_done
        if load_env and not _load_dotenv_done:
            try:
                load_dotenv()
            finally:
                _load_dotenv_done = True
        self.api_key = (
            api_key.strip() or None
            if api_key is not None
            else os.getenv("GEMINI_API_KEY", "").strip() or None
        )
        self.model = (
            model.strip() or GEMINI_EMBEDDING_MODEL
            if model is not None
            else os.getenv("EMBEDDING_MODEL", "").strip() or GEMINI_EMBEDDING_MODEL
        )
        selected_dimension = (
            dimension
            if dimension is not None
            else _env_int("EMBEDDING_DIMENSION", DEFAULT_EMBEDDING_DIMENSION)
        )
        if selected_dimension < 1 or selected_dimension > 3072:
            selected_dimension = DEFAULT_EMBEDDING_DIMENSION
        self.dimension = selected_dimension
        self.batch_size = (
            batch_size
            if batch_size is not None
            else _env_int("EMBEDDING_BATCH_SIZE", DEFAULT_EMBEDDING_BATCH_SIZE)
        )
        self.batch_size = max(1, int(self.batch_size))
        self.timeout = (
            float(timeout)
            if timeout is not None
            else _env_float(
                "EMBEDDING_TIMEOUT_SECONDS", DEFAULT_EMBEDDING_TIMEOUT_SECONDS
            )
        )
        if self.timeout <= 0 or not math.isfinite(self.timeout):
            self.timeout = DEFAULT_EMBEDDING_TIMEOUT_SECONDS
        self.notifier = notifier or get_quota_notifier()

    def _notify_quota(self, exc: EmbeddingQuotaExceededError, operation: str) -> None:
        try:
            self.notifier.notify(
                component="embedding",
                provider="gemini",
                operation="ingestion" if operation == "ingestion" else "query",
                model=self.model,
                retry_after_seconds=exc.retry_after_seconds,
            )
        except Exception:  # noqa: BLE001 - kuota tetap dilaporkan walau notifier gagal
            logger.warning("Notifikasi kuota embedding gagal; aplikasi tetap berjalan.")

    def _call_with_timeout(self, fn: Callable[[], Any]) -> Any:
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(fn)
        try:
            return future.result(timeout=self.timeout)
        except (FuturesTimeout, TimeoutError) as exc:
            future.cancel()
            raise EmbeddingTimeoutError(
                "Embedding Gemini tidak merespons dalam batas waktu. Coba lagi nanti."
            ) from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def _embed_batch(
        self, texts: list[str], *, task_type: str, operation: str
    ) -> list[list[float]]:
        # Per provider batch call metric
        from generative.metrics import get_metrics_registry

        _m = get_metrics_registry()
        _m.increment("embedding_calls_total")
        _m.increment("embedding_batches_total")
        _m.increment("embedding_texts_total", len(texts))
        if not self.api_key:
            raise EmbeddingNotConfiguredError("GEMINI_API_KEY belum diset.")
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except Exception as exc:
            raise EmbeddingNotConfiguredError(
                "Paket `google-genai` belum terpasang. Jalankan `pip install google-genai`."
            ) from exc

        client = genai.Client(api_key=self.api_key)

        def request() -> Any:
            return client.models.embed_content(
                model=self.model,
                contents=cast(Any, texts),
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=self.dimension,
                ),
            )

        try:
            response = self._call_with_timeout(request)
        except EmbeddingError as exc:
            if isinstance(exc, EmbeddingQuotaExceededError):
                self._notify_quota(exc, operation)
            raise
        except Exception as exc:
            mapped = _map_provider_error(exc)
            if isinstance(mapped, EmbeddingQuotaExceededError):
                self._notify_quota(mapped, operation)
            raise mapped from exc

        embeddings = getattr(response, "embeddings", None) or []
        if len(embeddings) != len(texts):
            raise EmbeddingError(
                "Gemini mengembalikan jumlah vector yang tidak sesuai."
            )
        vectors: list[list[float]] = []
        for embedding in embeddings:
            raw_values = getattr(embedding, "values", None)
            if raw_values is None:
                raise EmbeddingError("Gemini mengembalikan vector kosong.")
            try:
                values = [float(value) for value in raw_values]
            except (TypeError, ValueError) as exc:
                raise EmbeddingError(
                    "Gemini mengembalikan nilai vector yang tidak valid."
                ) from exc
            if len(values) != self.dimension:
                raise EmbeddingError(
                    f"Dimensi embedding Gemini {len(values)}; diharapkan {self.dimension}."
                )
            vectors.append(_normalize(values))
        return vectors

    def embed_documents(
        self, documents: list[str], *, operation: str = "ingestion"
    ) -> list[list[float]]:
        """Embed daftar dokumen dengan `RETRIEVAL_DOCUMENT`; order dipertahankan."""
        import time as _time

        from generative.metrics import get_metrics_registry

        _metrics = get_metrics_registry()
        _metrics.increment("embedding_documents_calls_total")
        _start = _time.perf_counter()
        try:
            _result = self._embed_documents_impl(documents, operation=operation)
        except Exception:
            _metrics.increment("embedding_errors_total")
            raise
        finally:
            _metrics.observe_latency(
                "embedding_latency_seconds", _time.perf_counter() - _start
            )
        return _result

    def _embed_documents_impl(
        self, documents: list[str], *, operation: str = "ingestion"
    ) -> list[list[float]]:
        if not isinstance(documents, list):
            raise EmbeddingInvalidInputError("documents harus berupa list[str].")
        if not documents:
            return []
        for document in documents:
            if not isinstance(document, str):
                raise EmbeddingInvalidInputError("Setiap dokumen harus berupa teks.")
            if not document.strip():
                raise EmbeddingInvalidInputError(
                    "Dokumen embedding tidak boleh kosong."
                )
        vectors: list[list[float]] = []
        for start in range(0, len(documents), self.batch_size):
            batch = documents[start : start + self.batch_size]
            vectors.extend(
                self._embed_batch(
                    batch, task_type=RETRIEVAL_DOCUMENT, operation=operation
                )
            )
        return vectors

    def embed_query(self, query: str, *, operation: str = "query") -> list[float]:
        """Embed satu query dengan `RETRIEVAL_QUERY` + validasi + normalisasi."""
        import time as _time

        from generative.metrics import get_metrics_registry

        _metrics = get_metrics_registry()
        _metrics.increment("embedding_query_calls_total")
        _start = _time.perf_counter()
        try:
            _result = self._embed_query_impl(query, operation=operation)
        except Exception:
            _metrics.increment("embedding_errors_total")
            raise
        finally:
            _metrics.observe_latency(
                "embedding_latency_seconds", _time.perf_counter() - _start
            )
        return _result

    def _embed_query_impl(self, query: str, *, operation: str = "query") -> list[float]:
        if not isinstance(query, str):
            raise EmbeddingInvalidInputError("Query embedding harus berupa teks.")
        if not query.strip():
            raise EmbeddingInvalidInputError("Query embedding tidak boleh kosong.")
        return self._embed_batch(
            [query.strip()], task_type=RETRIEVAL_QUERY, operation=operation
        )[0]


_default_embedding_client: GeminiEmbeddingClient | None = None


def get_gemini_embedding_client() -> GeminiEmbeddingClient:
    global _default_embedding_client
    if _default_embedding_client is None:
        _default_embedding_client = GeminiEmbeddingClient()
    return _default_embedding_client


def gemini_document_embedding(texts: list[str]) -> list[list[float]]:
    """`EmbeddingFn` production untuk `RETRIEVAL_DOCUMENT`."""
    return get_gemini_embedding_client().embed_documents(texts)


def gemini_query_embedding(texts: list[str]) -> list[list[float]]:
    """`EmbeddingFn` production untuk satu/lebih query `RETRIEVAL_QUERY`."""
    if not isinstance(texts, list):
        raise EmbeddingInvalidInputError("texts harus berupa list[str].")
    client = get_gemini_embedding_client()
    return [client.embed_query(text) for text in texts]
