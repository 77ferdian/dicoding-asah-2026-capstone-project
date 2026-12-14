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


def test_chat_greeting_tanpa_llm(client):
    called = {"n": 0}

    def transport(req):
        called["n"] += 1
        return json.dumps({"executiveSummary": "x", "actionableRecommendations": []})

    app.state.llm_transport = transport

    for question in (
        "halo",
        "assalamualaikum kak",
        "selamat siang",
        "selamat pagi admin",
        "assalamualaikum warahmatullahi wabarakatuh",
    ):
        r = client.post("/chat", json={"question": question})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "greeting"
        assert body["evidence"] == []
        assert body["cached"] is False
        assert "Lintang Bakso" in body["answer"]
        assert "sentimen" in body["answer"].lower() or "Sentimen" in body["answer"]
    assert called["n"] == 0


def test_chat_greeting_plus_pertanyaan_tidak_intercept(client):
    r = client.post(
        "/chat", json={"question": "halo, bagaimana sentimen harga?"}
    )
    assert r.status_code == 200
    assert r.json()["intent"] == IN_TANYA_SENTIMEN

    r = client.post(
        "/chat", json={"question": "halo, apa saran untuk promosi?"}
    )
    assert r.status_code == 200
    assert r.json()["intent"] == IN_MINTA_SARAN_BISNIS


def test_chat_help_tanpa_llm(client):
    called = {"n": 0}

    def transport(req):
        called["n"] += 1
        return json.dumps({"executiveSummary": "x", "actionableRecommendations": []})

    app.state.llm_transport = transport

    for question in ("bantuan", "help", "bisa apa saja?", "cara pakai"):
        r = client.post("/chat", json={"question": question})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "help"
        assert body["evidence"] == []
        assert body["cached"] is False
        assert "Lintang Bakso" in body["answer"]
        # suggested questions present
        assert "suggested_questions" in body
        assert len(body["suggested_questions"]) >= 3
    assert called["n"] == 0


def test_chat_greeting_suggested_questions(client):
    r = client.post("/chat", json={"question": "halo"})
    assert r.status_code == 200
    body = r.json()
    assert body["intent"] == "greeting"
    assert "suggested_questions" in body
    assert len(body["suggested_questions"]) >= 3
    # first suggestion should be example about sentimen
    assert any("sentimen" in q.lower() for q in body["suggested_questions"])


def test_chat_ooc_evidence_source_and_suggestions(client):
    r = client.post("/chat", json={"question": "siapa presiden?"})
    assert r.status_code == 200
    body = r.json()
    assert body["intent"] == "di_luar_konteks"
    assert body["evidence_source"] == "not_applicable"
    assert "suggested_questions" in body
    assert len(body["suggested_questions"]) >= 3


def test_chat_unanswered_log_event(client, tmp_path, monkeypatch):
    log_path = tmp_path / "logs" / "unanswered.jsonl"
    monkeypatch.setenv("CHAT_FEEDBACK_LOG_PATH", str(log_path))

    def fake_insight(**kwargs):
        return {
            "executiveSummary": "Data tidak cukup.",
            "actionableRecommendations": [],
            "statistik": {},
            "cached": False,
            "evidence": [],
            "evidence_source": "no_match",
            "degraded": True,
            "warnings": ["Tidak ada bukti"],
            "retry_after_seconds": None,
            "fallback_used": False,
            "fallback_provider": None,
            "fallback_attempted": False,
        }

    monkeypatch.setattr("api.main.generate_insight", fake_insight)

    r = client.post(
        "/chat",
        json={"question": "Bagaimana sentimen pelanggan soal harga?"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["evidence_source"] == "no_match"

    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    events = [__import__("json").loads(line) for line in lines]
    unanswered = [e for e in events if e.get("event") == "unanswered"]
    assert len(unanswered) == 1
    ev = unanswered[0]
    assert ev["evidence_source"] == "no_match"
    assert ev["intent"] == IN_TANYA_SENTIMEN
    assert ev["degraded"] is True
    # raw question tidak tersimpan
    assert "Bagaimana sentimen pelanggan soal harga?" not in log_path.read_text(
        encoding="utf-8"
    )


def test_chat_unanswered_log_event_keyword_fallback_no_match(
    client, tmp_path, monkeypatch
):
    log_path = tmp_path / "logs" / "unanswered.jsonl"
    monkeypatch.setenv("CHAT_FEEDBACK_LOG_PATH", str(log_path))

    def fake_insight(**kwargs):
        return {
            "executiveSummary": "Data tidak cukup.",
            "actionableRecommendations": [],
            "statistik": {},
            "cached": False,
            "evidence": [],
            "evidence_source": "keyword_fallback_no_match",
            "degraded": True,
            "warnings": [],
            "retry_after_seconds": None,
            "fallback_used": False,
            "fallback_provider": None,
            "fallback_attempted": False,
        }

    monkeypatch.setattr("api.main.generate_insight", fake_insight)

    r = client.post(
        "/chat", json={"question": "Apa yang paling sering dikeluhkan tentang pelayanan?"}
    )
    assert r.status_code == 200
    assert r.json()["evidence_source"] == "keyword_fallback_no_match"
    assert log_path.exists()


def test_chat_feedback_valid(client, tmp_path, monkeypatch):
    log_path = tmp_path / "logs" / "chat_feedback.jsonl"
    monkeypatch.setenv("CHAT_FEEDBACK_LOG_PATH", str(log_path))
    payload = {
        "question": "Bagaimana sentimen harga?",
        "intent": "tanya_sentimen",
        "helpful": True,
        "reason": "Jawaban sesuai",
        "evidence_source": "semantic_chroma",
        "degraded": False,
        "fallback_used": False,
    }
    r = client.post("/chat/feedback", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["logged"] is True

    # File harus ada dan aman (tanpa data sensitif)
    assert log_path.exists()
    text = log_path.read_text(encoding="utf-8")
    assert "question" not in text or "question_hash" in text  # key boleh hash saja
    assert "evidence" not in text.lower() or "evidence_source" in text.lower()
    lower = text.lower()
    assert "prompt" not in lower
    assert "api_key" not in lower
    assert "x-api-key" not in lower
    # pertanyaan mentah tidak boleh tersimpan default
    assert "Bagaimana sentimen harga?" not in text
    # hash SHA-256 64 hex ada
    import re as _re

    assert _re.search(r"[0-9a-f]{64}", text)


def test_chat_feedback_helpful_bool_wajib(client):
    payload = {
        "question": "Bagaimana sentimen harga?",
        "intent": "tanya_sentimen",
        "helpful": "ya",
    }
    r = client.post("/chat/feedback", json=payload)
    assert r.status_code == 422


def test_chat_feedback_log_gagal_tetap_200(client, monkeypatch, tmp_path):
    # Path ke lokasi tidak valid lintas OS (parent berupa file, bukan direktori)
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("CHAT_FEEDBACK_LOG_PATH", str(blocker / "chat_feedback.jsonl"))
    payload = {
        "question": "Pertanyaan apa?",
        "intent": "tanya_sentimen",
        "helpful": False,
    }
    r = client.post("/chat/feedback", json=payload)
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["logged"] is False


def test_chat_feedback_auth(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "rahasia")
    payload = {
        "question": "Pertanyaan apa?",
        "intent": "tanya_sentimen",
        "helpful": True,
    }
    r = client.post("/chat/feedback", json=payload)
    assert r.status_code == 401
    r_ok = client.post(
        "/chat/feedback", json=payload, headers={"X-API-Key": "rahasia"}
    )
    assert r_ok.status_code == 200


def test_chat_clarification_ambiguous_tanpa_llm(client):
    called = {"n": 0}

    def transport(req):
        called["n"] += 1
        return json.dumps({"executiveSummary": "x", "actionableRecommendations": []})

    app.state.llm_transport = transport

    for question in ("kalau harganya?", "lalu?", "maksudnya yang tadi"):
        r = client.post("/chat", json={"question": question})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "clarification"
        assert body["evidence"] == []
        assert body["cached"] is False
        assert body["answer"]
        assert "suggested_questions" in body
        assert len(body["suggested_questions"]) >= 1
    assert called["n"] == 0


def test_chat_clarification_sapaan_dan_pertanyaan_nyata(client):
    # sapaan + pertanyaan nyata -> tetap intent bisnis
    r = client.post(
        "/chat", json={"question": "halo kalau harga Lintang Bakso?"}
    )
    assert r.status_code == 200
    assert r.json()["intent"] == IN_TANYA_SENTIMEN


def test_chat_in_context_metadata_exposure(client):
    r = client.post(
        "/chat",
        json={"question": "Bagaimana sentimen pelanggan soal harga?"},
    )
    assert r.status_code == 200
    body = r.json()
    # metadata fields present
    assert "evidence_source" in body
    assert "degraded" in body
    assert "warnings" in body
    assert "retry_after_seconds" in body
    assert "fallback_used" in body
    assert "fallback_provider" in body
    assert "fallback_attempted" in body
    # suggested_questions for intent
    assert "suggested_questions" in body
    assert len(body["suggested_questions"]) >= 2
    # suggestions should include harga or sentimen
    assert any("harga" in q.lower() or "sentimen" in q.lower() for q in body["suggested_questions"])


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

import time as _time


def test_chat_rate_limit_enabled(client, monkeypatch, tmp_path):
    """429 saat melebihi batas; Retry-After header dikirim."""
    monkeypatch.setenv("CHAT_RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("CHAT_RATE_LIMIT_REQUESTS", "2")
    monkeypatch.setenv("CHAT_RATE_LIMIT_WINDOW_SECONDS", "5")

    from api.rate_limit import reset_rate_limiter_for_test

    reset_rate_limiter_for_test(
        max_requests=2, window_seconds=5, clock=lambda: _time.time()
    )

    def transport(req):
        return json.dumps({"executiveSummary": "x", "actionableRecommendations": []})

    app.state.llm_transport = transport

    # First two requests allowed
    for i in range(2):
        r = client.post("/chat", json={"question": "apa?"})
        assert r.status_code == 200

    # 3rd request should 429
    r = client.post("/chat", json={"question": "apa?"})
    assert r.status_code == 429
    headers = dict(r.headers)
    assert headers.get("retry-after") is not None, (
        f"Missing Retry-After header, got: {headers}"
    )
    # Reset limiter
    reset_rate_limiter_for_test(
        max_requests=20, window_seconds=60, clock=lambda: _time.time()
    )


def test_chat_rate_limit_disabled_default(client, monkeypatch):
    """When CHAT_RATE_LIMIT_ENABLED not set, rate limiting is off (no 429)."""
    monkeypatch.delenv("CHAT_RATE_LIMIT_ENABLED", raising=False)
    r = client.post("/chat", json={"question": "apa?"})
    assert r.status_code == 200


def test_metrics_endpoint_and_chat_counter(client, monkeypatch):
    from generative.metrics import reset_metrics_registry

    reset_metrics_registry(enabled=True)
    # /metrics should be JSON with counters and latency, no PII
    r_before = client.get("/metrics")
    assert r_before.status_code == 200
    snap = r_before.json()
    assert snap["enabled"] is True
    assert "counters" in snap
    assert "latency" in snap

    r = client.post("/chat", json={"question": "apa kabar?."})
    # "apa kabar?." classified greeting/handle? use plain business question
    r = client.post("/chat", json={"question": "Bagaimana sentimen harga?"})
    assert r.status_code == 200

    r_after = client.get("/metrics")
    snap = r_after.json()
    counters = snap["counters"]
    assert counters.get("chat_requests_total", 0) >= 2

    # no PII / raw question in response
    text = json.dumps(snap)
    assert "Bagaimana sentimen harga?" not in text
    assert "api_key" not in text.lower()
    assert "ulasan" not in text.lower()

    # cleanup
    reset_metrics_registry(enabled=True)


def test_greeting_contains_required_description_and_time_specific_opener(client):
    r = client.post("/chat", json={"question": "selamat siang"})
    assert r.status_code == 200
    answer = r.json()["answer"]
    assert answer.startswith("Selamat siang")
    assert (
        "Halo, ada yang bisa dibantu? Deskripsi: bisa tanya soal rasa, harga, "
        "pelayanan, tempat, sentimen, saran bisnis, atau perbandingan kompetitor."
    ) in answer

    r = client.post("/chat", json={"question": "assalamualaikum"})
    assert r.json()["answer"].startswith("Waalaikumsalam")
