"""Transport provider nyata untuk `LLMClient`.

- Gemini memakai SDK resmi `google-genai`.
- Groq memakai SDK resmi `groq`.

API key TIDAK pernah dicatat/dikembalikan. Kredensial tetap di `.env`.
"""

from __future__ import annotations

from generative.errors import (
    LLMError,
    LLMNotConfiguredError,
    LLMQuotaExceededError,
)
from generative.llm import LLMRequest
from generative.quota import extract_retry_after_seconds, is_quota_error

GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"
GROQ_DEFAULT_MODEL = "openai/gpt-oss-20b"


def gemini_transport(req: LLMRequest) -> str:
    if not req.api_key:
        raise LLMNotConfiguredError("GEMINI_API_KEY belum diset.")
    try:
        from google import genai  # type: ignore
    except Exception as exc:
        raise LLMNotConfiguredError(
            "Paket `google-genai` belum terpasang. Jalankan `pip install google-genai`."
        ) from exc

    model = (req.model or GEMINI_DEFAULT_MODEL).strip()
    client = genai.Client(api_key=req.api_key)
    try:
        response = client.models.generate_content(model=model, contents=req.prompt)
    except Exception as exc:
        raise _map_provider_error(exc, provider="gemini") from exc
    text = getattr(response, "text", None)
    if not text:
        # beberapa versi menyimpan teks di candidates; ambil fallback sederhana
        candidates = response.candidates or []
        if candidates:
            content = candidates[0].content
            if content is not None:
                parts = content.parts or []
                if parts:
                    text = parts[0].text
    if not text:
        raise LLMError("Gemini mengembalikan respons kosong.")
    return str(text).strip()


def groq_transport(req: LLMRequest) -> str:
    if not req.api_key:
        raise LLMNotConfiguredError("GROQ_API_KEY belum diset.")
    try:
        from groq import Groq  # type: ignore
    except Exception as exc:
        raise LLMNotConfiguredError(
            "Paket `groq` belum terpasang. Jalankan `pip install groq`."
        ) from exc

    model = (req.model or GROQ_DEFAULT_MODEL).strip()
    client = Groq(api_key=req.api_key)
    try:
        completion = client.chat.completions.create(
            messages=[{"role": "user", "content": req.prompt}],
            model=model,
            temperature=0.2,
        )
    except Exception as exc:
        raise _map_provider_error(exc, provider="groq") from exc
    try:
        text = completion.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise LLMError("Groq mengembalikan respons kosong.") from exc
    if not text:
        raise LLMError("Groq mengembalikan respons kosong.")
    return str(text).strip()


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
)


def _map_provider_error(exc: Exception, provider: str) -> LLMError:
    text = f"{type(exc).__name__} {exc}".lower()
    if is_quota_error(exc):
        return LLMQuotaExceededError(
            f"Kuota AI {provider} habis saat ini, coba lagi nanti.",
            retry_after_seconds=extract_retry_after_seconds(exc),
        )
    if any(marker in text for marker in _API_KEY_MARKERS):
        return LLMNotConfiguredError(
            f"API key {provider} tidak valid. Periksa kunci di `.env`, jangan commit kunci."
        )
    if any(marker in text for marker in ("timeout", "timed out", "deadline")):
        from generative.errors import LLMTimeoutError

        return LLMTimeoutError(
            f"LLM {provider} tidak merespons dalam batas waktu. Coba lagi nanti."
        )
    return LLMError(f"Gagal memanggil {provider}. Silakan coba lagi nanti.")


def default_transport(req: LLMRequest) -> str:
    if req.provider == "gemini":
        return gemini_transport(req)
    if req.provider == "groq":
        return groq_transport(req)
    raise LLMNotConfiguredError(f"Provider LLM tidak dikenal: {req.provider}")
