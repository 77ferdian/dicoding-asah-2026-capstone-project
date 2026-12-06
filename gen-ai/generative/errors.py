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


class LLMInvalidInputError(LLMError):
    """Input pertanyaan/prompt tidak valid (kosong atau terlalu panjang)."""


class LLMNotConfiguredError(LLMError):
    """Klien LLM tidak punya API key atau transport."""
