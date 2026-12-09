"""Pengujian klien LLM: konfigurasi env, timeout, dan penanganan error.

Klien diuji dengan `transport` tiruan supaya tidak butuh API key asli/ jaringan.
"""

import time

import pytest

from generative.errors import (
    LLMError,
    LLMInvalidInputError,
    LLMQuotaExceededError,
    LLMTimeoutError,
)
from generative.llm import LLMClient

# ---------- konfigurasi provider dari environment ----------


def test_provider_gemini_dipilih_jika_gemini_api_key_ada(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-gemini")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = LLMClient()
    assert client.provider == "gemini"
    assert client.api_key == "kunci-gemini"


def test_provider_groq_dipilih_jika_hanya_groq_api_key_ada(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "kunci-groq")
    client = LLMClient()
    assert client.provider == "groq"
    assert client.api_key == "kunci-groq"


def test_provider_eksplisit_menang_di_atas_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-gemini")
    monkeypatch.setenv("GROQ_API_KEY", "kunci-groq")
    client = LLMClient(provider="groq", api_key="kunci-eksplisit")
    assert client.provider == "groq"
    assert client.api_key == "kunci-eksplisit"


def test_timeout_default_30_detik(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = LLMClient()
    assert client.timeout == 30.0


def test_timeout_dari_env_llm_timeout(monkeypatch):
    monkeypatch.setenv("LLM_TIMEOUT", "12")
    client = LLMClient()
    assert client.timeout == 12.0


# ---------- validasi input ----------


def test_input_kosong_ditolak():
    client = LLMClient(api_key="x", transport=lambda req: "ok")
    with pytest.raises(LLMInvalidInputError):
        client.generate("   ")


def test_input_terlalu_panjang_ditolak():
    client = LLMClient(api_key="x", transport=lambda req: "ok", max_prompt_chars=10)
    with pytest.raises(LLMInvalidInputError):
        client.generate("a" * 11)


def test_prompt_valid_dikembalikan_oleh_transport():
    dilihat = {}

    def transport(req):
        dilihat["prompt"] = req.prompt
        dilihat["timeout"] = req.timeout
        dilihat["provider"] = req.provider
        dilihat["api_key"] = req.api_key
        return "  hasil  "

    client = LLMClient(api_key="k", transport=transport, provider="gemini")
    assert client.generate("halo") == "hasil"
    assert dilihat == {
        "prompt": "halo",
        "timeout": 30.0,
        "provider": "gemini",
        "api_key": "k",
    }


# ---------- penanganan error ----------


def test_timeout_transport_dibungkus_llm_timeout_error():
    def transport(req):
        raise TimeoutError("terlalu lama")

    client = LLMClient(api_key="k", transport=transport)
    with pytest.raises(LLMTimeoutError):
        client.generate("halo")


def test_transport_melewati_batas_waktu():
    def transport(req):
        time.sleep(req.timeout + 0.5)
        return "telat"

    client = LLMClient(api_key="k", transport=transport, timeout=0.05)
    with pytest.raises(LLMTimeoutError):
        client.generate("halo")


def test_kuota_habis_terdeteksi():
    def transport(req):
        raise LLMQuotaExceededError("quota exceeded")

    client = LLMClient(api_key="k", transport=transport)
    with pytest.raises(LLMQuotaExceededError):
        client.generate("halo")


def test_transport_melempar_llm_timeout_diteruskan():
    def transport(req):
        raise LLMTimeoutError("timeout dari provider")

    client = LLMClient(api_key="k", transport=transport)
    with pytest.raises(LLMTimeoutError):
        client.generate("halo")


def test_error_transport_generik_dibungkus_llm_error():
    def transport(req):
        raise RuntimeError("provider error")

    client = LLMClient(api_key="k", transport=transport)
    with pytest.raises(LLMError):
        client.generate("halo")


def test_generate_tanpa_api_key_dan_tanpa_transport_gagal_jelas(monkeypatch):
    # isolasi env supaya `.env` (kunci asli) tidak ikut terbaca
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("generative.llm._load_dotenv_done", True)
    client = LLMClient(api_key=None, transport=None, load_env=False)
    with pytest.raises(LLMError, match="API key"):
        client.generate("halo")
