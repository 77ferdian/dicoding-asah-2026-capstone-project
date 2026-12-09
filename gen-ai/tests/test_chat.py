"""Pengujian endpoint POST /chat: router intent, validasi, auth, error LLM.

LLM di-mock lewat `app.state.llm_transport`. Tidak butuh API key asli/ jaringan.
"""

import json

import pytest
from fastapi.testclient import TestClient

from api.main import app
from generative.errors import LLMTimeoutError
from generative.prompts import (
    IN_ANALISIS_KOMPETITOR,
    IN_MINTA_SARAN_BISNIS,
    IN_TANYA_SENTIMEN,
)

DI_LUAR_KONTEKS = "di_luar_konteks"


def _transport_ok(req):
    return json.dumps(
        {
            "executiveSummary": "Ringkasan dummy.",
            "actionableRecommendations": ["Saran dummy."],
        }
    )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_KEY", "")
    app.state.llm_transport = _transport_ok
    with TestClient(app) as c:
        yield c
    app.state.llm_transport = None


def test_chat_4_intent_known(client):
    # Tanya sentimen
    r = client.post(
        "/chat", json={"question": "Bagaimana sentimen pelanggan soal harga?"}
    )
    assert r.status_code == 200
    assert r.json()["intent"] == IN_TANYA_SENTIMEN
    assert r.json()["answer"]
    # Minta saran bisnis
    r = client.post("/chat", json={"question": "Apa yang harus saya perbaiki dulu?"})
    assert r.status_code == 200
    assert r.json()["intent"] == IN_MINTA_SARAN_BISNIS
    # Analisis kompetitor
    r = client.post("/chat", json={"question": "Kenapa Bakso Mas Roy lebih ramai?"})
    assert r.status_code == 200
    assert r.json()["intent"] == IN_ANALISIS_KOMPETITOR
    # Di luar konteks
    r = client.post("/chat", json={"question": "Siapa presiden Indonesia?"})
    assert r.status_code == 200
    assert r.json()["intent"] == DI_LUAR_KONTEKS


def test_chat_in_context_response_shape(client):
    r = client.post(
        "/chat",
        json={"question": "Apa yang paling sering dikeluhkan tentang pelayanan?"},
    )
    body = r.json()
    assert r.status_code == 200
    assert body["intent"] == IN_TANYA_SENTIMEN
    assert isinstance(body["answer"], str) and len(body["answer"]) > 0
    assert isinstance(body["evidence"], list)
    assert body["cached"] is False
    assert body["executiveSummary"] == "Ringkasan dummy."
    assert body["actionableRecommendations"] == ["Saran dummy."]


def test_chat_ooc_ditolak_sopan_tanpa_llm(client, monkeypatch):
    called = {"n": 0}

    def transport(req):
        called["n"] += 1
        return json.dumps({"executiveSummary": "x", "actionableRecommendations": []})

    app.state.llm_transport = transport
    for question in (
        "Resep bakso yang enak gimana?",
        "Siapa presiden Indonesia?",
        "Cuaca Surabaya hari ini?",
        "Tolong buatkan kode Python",
        "Berapa omzet Lintang Bakso bulan lalu?",
        "Rekomendasi film bagus dong",
    ):
        r = client.post("/chat", json={"question": question})
        assert r.status_code == 200
        assert r.json()["intent"] == DI_LUAR_KONTEKS
        assert r.json()["answer"]
        assert r.json()["evidence"] == []
    assert called["n"] == 0


def test_chat_validation_kosong(client):
    r = client.post("/chat", json={"question": "   "})
    assert r.status_code == 422 and r.json()["error"] == "validation_error"


def test_chat_validation_terlalu_pendek(client):
    r = client.post("/chat", json={"question": "a"})
    assert r.status_code == 422


def test_chat_validation_terlalu_panjang(client):
    r = client.post("/chat", json={"question": "a" * 2001})
    assert r.status_code == 422


def test_chat_aspect_invalid(client):
    r = client.post("/chat", json={"question": "gimana sentimen?", "aspect": "xyz"})
    assert r.status_code == 422


def test_chat_api_key_auth(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "rahasia")
    app.state.llm_transport = _transport_ok
    r_unauth = client.post("/chat", json={"question": "gimana sentimen pelayanan?"})
    assert r_unauth.status_code == 401
    r_ok = client.post(
        "/chat",
        json={"question": "gimana sentimen pelayanan?"},
        headers={"X-API-Key": "rahasia"},
    )
    assert r_ok.status_code == 200


def test_chat_llm_timeout_pesan_ramah(client):
    def transport(req):
        raise LLMTimeoutError("timeout")

    app.state.llm_transport = transport
    r = client.post("/chat", json={"question": "gimana sentimen pelayanan?"})
    assert r.status_code == 503
    body = r.json()
    assert body["error"]
    assert "sibuk" in body["detail"].lower() or "coba lagi" in body["detail"].lower()
