"""Kelas error untuk klien LLM.

Semua error adalah anak dari `LLMError` supaya endpoint cukup menangkap
`LLMError` dan mengonversi ke respons terstruktur, bukan crash.
"""


class LLMError(Exception):
    """Error dasar untuk panggilan LLM."""


class LLMTimeoutError(LLMError):
    """LLM tidak merespons dalam batas waktu."""


class LLMQuotaExceededError(LLMError):
    """Kuota/rate limit provider habis."""

    def __init__(
        self, message: str, *, retry_after_seconds: float | None = None
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMInvalidInputError(LLMError):
    """Input pertanyaan/prompt tidak valid (kosong atau terlalu panjang)."""


class LLMNotConfiguredError(LLMError):
    """Klien LLM tidak punya API key atau transport."""


class EmbeddingError(Exception):
    """Error dasar untuk embedding; pesan aman tanpa kunci/raw provider error."""


class EmbeddingTimeoutError(EmbeddingError):
    """Provider embedding tidak merespons dalam batas waktu."""


class EmbeddingQuotaExceededError(EmbeddingError):
    """Kuota/rate limit embedding habis."""

    def __init__(
        self, message: str, *, retry_after_seconds: float | None = None
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class EmbeddingInvalidInputError(EmbeddingError):
    """Input embedding kosong, salah tipe, terlalu panjang, atau tidak valid."""


class EmbeddingNotConfiguredError(EmbeddingError):
    """Kunci API/paket/dependency embedding tidak tersedia."""
