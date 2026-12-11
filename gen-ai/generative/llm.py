"""Klien LLM ringan dengan konfigurasi environment, timeout, dan error terstruktur.

Tujuan: memanggil LLM (Gemini/Groq) tanpa crash ketika provider lambat/
kuota habis/input tidak valid, dan tanpa mengunci API key.
Default transport `generative.providers.default_transport` memakai SDK provider
resmi (`google-genai` Gemini utama, `groq` Groq cadangan); `transport` bisa
disuntikkan untuk tes atau adapter kustom.

Provider dipilih dari environment:
- `LLM_PROVIDER` eksplisit: `gemini` | `groq`.
- Kalau kosong: `GEMINI_API_KEY` ada -> `gemini`, elif `GROQ_API_KEY` ada -> `groq`,
  else `gemini`.
API key: `GEMINI_API_KEY` / `GROQ_API_KEY` (dimuat dari `.env` bila ada).
Timeout: `LLM_TIMEOUT` detik (default 30).
Batas prompt: `LLM_MAX_PROMPT_CHARS` (default 8000).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass

from dotenv import load_dotenv

from generative.errors import (
    LLMError,
    LLMInvalidInputError,
    LLMNotConfiguredError,
    LLMQuotaExceededError,
    LLMTimeoutError,
)
from generative.quota import (
    QuotaNotifier,
    extract_retry_after_seconds,
    get_quota_notifier,
    is_quota_error,
    logger,
)

DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_PROMPT_CHARS = 8000
VALID_PROVIDERS = ("gemini", "groq")

# Penanda kuota/rate-limit pada pesan error provider.
_QUOTA_MARKERS = (
    "quota",
    "rate limit",
    "rate_limit",
    "ratelimit",
    "429",
    "resource exhausted",
    "kuota",
    "habis",
    "too many requests",
)

_load_dotenv_done = False


@dataclass
class LLMRequest:
    """Data permintaan yang diteruskan ke transport LLM."""

    prompt: str
    provider: str
    api_key: str | None
    model: str | None
    timeout: float


# transport: menerima LLMRequest, mengembalikan teks; boleh melempar LLMError/TimeoutError.
LLMTransport = Callable[[LLMRequest], str]


def default_transport(req: LLMRequest) -> str:
    """Transport provider nyata (Gemini/Groq); impor lambat hindari circular import."""
    from generative.providers import default_transport as _impl

    return _impl(req)


def _truthy_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    if value <= 0:
        return default
    return value


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    if value <= 0:
        return default
    return value


def _is_quota_error(exc: BaseException) -> bool:
    """Kuota/rate-limit shared classifier; invalid key/timeout/500 bukan kuota."""
    return is_quota_error(exc)


def _retry_after(exc: BaseException) -> float | None:
    direct = getattr(exc, "retry_after_seconds", None)
    if direct is not None:
        return float(direct)
    return extract_retry_after_seconds(exc)


def _event_model(req: LLMRequest, provider: str) -> str | None:
    if req.model:
        return req.model
    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
    if provider == "groq":
        return os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-20b"
    return None


def _call_transport_once(transport: LLMTransport, req: LLMRequest) -> str:
    """Satu provider call; tidak ada retry/fallback tersembunyi."""
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(transport, req)
        try:
            output = future.result(timeout=req.timeout)
        except FuturesTimeout as exc:
            future.cancel()
            raise LLMTimeoutError(
                f"LLM tidak merespons dalam {req.timeout:g} detik. "
                "Layanan AI sedang sibuk, mohon tunggu sebentar atau coba lagi nanti."
            ) from exc
        except TimeoutError as exc:
            raise LLMTimeoutError(
                f"LLM tidak merespons dalam {req.timeout:g} detik. "
                "Layanan AI sedang sibuk, mohon tunggu sebentar atau coba lagi nanti."
            ) from exc
        except LLMTimeoutError:
            raise
        except LLMQuotaExceededError:
            raise
        except LLMInvalidInputError:
            raise
        except LLMError:
            raise
        except Exception as exc:
            if _is_quota_error(exc):
                raise LLMQuotaExceededError(
                    "Kuota AI habis saat ini, coba lagi nanti.",
                    retry_after_seconds=extract_retry_after_seconds(exc),
                ) from exc
            if isinstance(exc, TimeoutError):
                raise LLMTimeoutError(
                    "LLM tidak merespons dalam batas waktu. Coba lagi nanti."
                ) from exc
            raise LLMError("Gagal memanggil LLM. Silakan coba lagi nanti.") from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    if output is None:
        raise LLMError("LLM mengembalikan respons kosong.")
    text = output if isinstance(output, str) else str(output)
    text = text.strip()
    if not text:
        raise LLMError("LLM mengembalikan respons kosong.")
    return text


class LLMClient:
    """Klien LLM provider-agnostik.

    Bila `transport` tidak disuntik, memakai `default_transport` (provider nyata
    Gemini/Groq) dengan API key dari `.env`. Bila `transport` disuntik, jaringan
    tidak dipanggil oleh klien ini (adapter memutuskan). Semua error dari
    transport dinormalisasi ke kelas `LLMError`.
    """

    def __init__(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        max_prompt_chars: int | None = None,
        transport: LLMTransport | None = None,
        load_env: bool = True,
        notifier: QuotaNotifier | None = None,
        operation: str = "chat",
    ):
        global _load_dotenv_done
        if load_env and not _load_dotenv_done:
            try:
                load_dotenv()
            finally:
                _load_dotenv_done = True

        # Provider
        explicit_provider = (provider or _truthy_env("LLM_PROVIDER")).lower()
        if explicit_provider:
            if explicit_provider not in VALID_PROVIDERS:
                raise LLMError(
                    f"Provider LLM tidak dikenal: '{explicit_provider}'. "
                    f"Pilih salah satu dari {', '.join(VALID_PROVIDERS)}."
                )
            chosen_provider = explicit_provider
        elif _truthy_env("GEMINI_API_KEY"):
            chosen_provider = "gemini"
        elif _truthy_env("GROQ_API_KEY"):
            chosen_provider = "groq"
        else:
            chosen_provider = "gemini"
        self.provider = chosen_provider

        # API key
        if api_key is not None:
            self.api_key = api_key.strip() or None
        else:
            key_env = "GEMINI_API_KEY" if self.provider == "gemini" else "GROQ_API_KEY"
            self.api_key = _truthy_env(key_env) or None

        # Model
        if model is not None:
            self.model = model.strip() or None
        else:
            model_env = "GEMINI_MODEL" if self.provider == "gemini" else "GROQ_MODEL"
            self.model = _truthy_env(model_env) or None

        self.timeout = (
            float(timeout)
            if timeout is not None
            else _env_float("LLM_TIMEOUT", DEFAULT_TIMEOUT_SECONDS)
        )
        if self.timeout <= 0:
            self.timeout = DEFAULT_TIMEOUT_SECONDS
        self.max_prompt_chars = (
            int(max_prompt_chars)
            if max_prompt_chars is not None
            else _env_int("LLM_MAX_PROMPT_CHARS", DEFAULT_MAX_PROMPT_CHARS)
        )
        self.transport = transport
        self.notifier = notifier or get_quota_notifier()
        self.operation = (
            operation if operation in {"query", "ingestion", "chat"} else "chat"
        )
        self.fallback_attempted = False
        self.fallback_used = False
        self.fallback_provider: str | None = None
        self.last_retry_after_seconds: float | None = None

    # ---------- input validation ----------
    def _validate_prompt(self, prompt: str) -> str:
        if not isinstance(prompt, str):
            raise LLMInvalidInputError("Pertanyaan/prompt harus berupa teks.")
        stripped = prompt.strip()
        if not stripped:
            raise LLMInvalidInputError("Pertanyaan tidak boleh kosong.")
        if len(stripped) > self.max_prompt_chars:
            raise LLMInvalidInputError(
                f"Pertanyaan terlalu panjang (maks {self.max_prompt_chars} karakter)."
            )
        return stripped

    # ---------- generate ----------
    def generate(self, prompt: str) -> str:
        """Kirim `prompt` ke LLM dan kembalikan teks hasilnya (sudah di-strip).

        Melempar LLMError subclass, bukan exception provider mentah.
        """
        import time as _time

        from generative.metrics import get_metrics_registry

        metrics = get_metrics_registry()
        metrics.increment("llm_calls_total")
        start = _time.perf_counter()
        self.fallback_attempted = False
        self.fallback_used = False
        self.fallback_provider = None
        self.last_retry_after_seconds = None
        clean_prompt = self._validate_prompt(prompt)
        transport = self.transport
        if transport is None:
            if not self.api_key:
                raise LLMNotConfiguredError(
                    "API key LLM belum diset. Isi GEMINI_API_KEY/GROQ_API_KEY atau "
                    "berikan `transport`."
                )
            transport = default_transport

        req = LLMRequest(
            prompt=clean_prompt,
            provider=self.provider,
            api_key=self.api_key,
            model=self.model,
            timeout=self.timeout,
        )
        try:
            return self._call_transport(transport, req)
        finally:
            elapsed = _time.perf_counter() - start
            metrics.observe_latency("llm_latency_seconds", elapsed)

    def _call_transport(self, transport: LLMTransport, req: LLMRequest) -> str:
        """Panggil Gemini/Groq; fallback otomatis hanya Gemini kuota -> Groq kuota..."""
        try:
            return _call_transport_once(transport, req)
        except LLMQuotaExceededError as exc:
            return self._call_transport_quota(transport, req, exc)

    def _call_transport_quota(
        self, transport: LLMTransport, req: LLMRequest, exc: LLMQuotaExceededError
    ) -> str:
        provider = req.provider or "gemini"
        primary_retry_after = _retry_after(exc)
        self.last_retry_after_seconds = primary_retry_after

        if provider != "gemini":
            self._notify_quota(
                req=req,
                provider=provider,
                retry_after_seconds=primary_retry_after,
                fallback_attempted=False,
                fallback_used=False,
                fallback_provider=None,
            )
            raise exc

        groq_api_key = os.getenv("GROQ_API_KEY", "").strip() or None
        can_fallback = bool(groq_api_key)
        if not can_fallback:
            self._notify_quota(
                req=req,
                provider="gemini",
                retry_after_seconds=primary_retry_after,
                fallback_attempted=False,
                fallback_used=False,
                fallback_provider=None,
            )
            raise exc

        fallback_req = LLMRequest(
            prompt=req.prompt,
            provider="groq",
            api_key=groq_api_key,
            model=os.getenv("GROQ_MODEL", "").strip() or None,
            timeout=req.timeout,
        )
        self.fallback_attempted = True
        self.fallback_provider = "groq"

        try:
            result = _call_transport_once(transport, fallback_req)
        except LLMQuotaExceededError as fallback_exc:
            fallback_retry_after = _retry_after(fallback_exc)
            final_retry_after = (
                fallback_retry_after
                if fallback_retry_after is not None
                else primary_retry_after
            )
            self.last_retry_after_seconds = final_retry_after
            self._notify_quota(
                req=req,
                provider="gemini",
                retry_after_seconds=primary_retry_after,
                fallback_attempted=True,
                fallback_used=False,
                fallback_provider="groq",
            )
            self._notify_quota(
                req=fallback_req,
                provider="groq",
                retry_after_seconds=fallback_retry_after,
                fallback_attempted=True,
                fallback_used=False,
                fallback_provider="groq",
            )
            raise LLMQuotaExceededError(
                "Kuota AI Gemini + Groq habis saat ini, coba lagi nanti.",
                retry_after_seconds=final_retry_after,
            ) from fallback_exc
        except Exception:
            self._notify_quota(
                req=req,
                provider="gemini",
                retry_after_seconds=primary_retry_after,
                fallback_attempted=True,
                fallback_used=False,
                fallback_provider="groq",
            )
            raise

        self.fallback_used = True
        self._notify_quota(
            req=req,
            provider="gemini",
            retry_after_seconds=primary_retry_after,
            fallback_attempted=True,
            fallback_used=True,
            fallback_provider="groq",
        )
        return result

    def _notify_quota(
        self,
        *,
        req: LLMRequest,
        provider: str,
        retry_after_seconds: float | None,
        fallback_attempted: bool,
        fallback_used: bool,
        fallback_provider: str | None,
    ) -> None:
        try:
            self.notifier.notify(
                component="generative",
                provider=provider,
                operation="query"
                if self.operation == "query"
                else "ingestion"
                if self.operation == "ingestion"
                else "chat",
                model=_event_model(req, provider),
                retry_after_seconds=retry_after_seconds,
                fallback_attempted=fallback_attempted,
                fallback_used=fallback_used,
                fallback_provider=fallback_provider,
            )
        except Exception:  # noqa: BLE001 - notifikasi kuota wajib failure-isolated
            logger.warning(
                "Notifikasi kuota generative gagal; aplikasi tetap berjalan."
            )
