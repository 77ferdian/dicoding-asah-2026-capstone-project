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
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from dataclasses import dataclass
from typing import Callable, Optional

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - python-dotenv seharusnya ada di proyek
    def load_dotenv(*args, **kwargs):
        return False

from generative.errors import (
    LLMError,
    LLMInvalidInputError,
    LLMNotConfiguredError,
    LLMQuotaExceededError,
    LLMTimeoutError,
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
    api_key: Optional[str]
    model: Optional[str]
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
    text = f"{type(exc).__name__} {exc}".lower()
    return any(marker in text for marker in _QUOTA_MARKERS)


class LLMClient:
    """Klien LLM provider-agnostik.

    Bila `transport` tidak disuntik, memakai `default_transport` (provider nyata
    Gemini/Groq) dengan API key dari `.env`. Bila `transport` disuntik, jaringan
    tidak dipanggil oleh klien ini (adapter memutuskan). Semua error dari
    transport dinormalisasi ke kelas `LLMError`.
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
        max_prompt_chars: Optional[int] = None,
        transport: Optional[LLMTransport] = None,
        load_env: bool = True,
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

        self.timeout = float(timeout) if timeout is not None else _env_float("LLM_TIMEOUT", DEFAULT_TIMEOUT_SECONDS)
        if self.timeout <= 0:
            self.timeout = DEFAULT_TIMEOUT_SECONDS
        self.max_prompt_chars = int(max_prompt_chars) if max_prompt_chars is not None else _env_int(
            "LLM_MAX_PROMPT_CHARS", DEFAULT_MAX_PROMPT_CHARS
        )
        self.transport = transport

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
        return self._call_transport(transport, req)

    def _call_transport(self, transport: LLMTransport, req: LLMRequest) -> str:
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
            except Exception as exc:  # noqa: BLE001 - normalisasi error provider
                if _is_quota_error(exc):
                    raise LLMQuotaExceededError(
                        "Kuota AI habis saat ini, coba lagi nanti."
                    ) from exc
                if isinstance(exc, TimeoutError):
                    raise LLMTimeoutError(
                        "LLM tidak merespons dalam batas waktu. Coba lagi nanti."
                    ) from exc
                raise LLMError(
                    "Gagal memanggil LLM. Silakan coba lagi nanti."
                ) from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        if output is None:
            raise LLMError("LLM mengembalikan respons kosong.")
        text = output if isinstance(output, str) else str(output)
        text = text.strip()
        if not text:
            raise LLMError("LLM mengembalikan respons kosong.")
        return text
