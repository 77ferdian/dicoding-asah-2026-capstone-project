"""Pengujian klien LLM memakai transport default provider nyata (tanpa jaringan)."""

from generative import llm as llm_mod
from generative.llm import LLMClient


def test_llm_client_memakai_default_transport_bila_tidak_disuntik(monkeypatch):
    dilihat = {}

    def fake_default(req):
        dilihat["provider"] = req.provider
        dilihat["prompt"] = req.prompt
        dilihat["api_key"] = req.api_key
        return "ok"

    monkeypatch.setattr(llm_mod, "default_transport", fake_default)
    client = LLMClient(api_key="k", provider="gemini", transport=None, load_env=False)
    assert client.generate("halo") == "ok"
    assert dilihat == {"provider": "gemini", "prompt": "halo", "api_key": "k"}


def test_tanpa_api_key_tetap_gagal_jelas(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm_mod, "default_transport", lambda req: "ok")
    client = LLMClient(api_key=None, transport=None, load_env=False)
    try:
        client.generate("halo")
    except Exception as exc:  # noqa: BLE001
        assert "API key" in str(exc)
    else:
        raise AssertionError("harus melempar error")


def test_api_key_salah_dipetakan_llm_not_configured():
    from generative.errors import LLMNotConfiguredError
    from generative.providers import _map_provider_error

    class ClientError(Exception):
        pass

    err = _map_provider_error(
        ClientError("API key not valid. API_KEY_INVALID"), provider="gemini"
    )
    assert isinstance(err, LLMNotConfiguredError)
    assert "tidak valid" in str(err)

    err2 = _map_provider_error(
        ClientError("Unauthorized: Invalid API Key"), provider="groq"
    )
    assert isinstance(err2, LLMNotConfiguredError)
    assert "tidak valid" in str(err2)
