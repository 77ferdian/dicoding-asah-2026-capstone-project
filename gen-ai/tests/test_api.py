"""Butuh folder models/ asli (hasil ekspor notebook). Dilewati jika belum ada."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

MODELS = Path(__file__).resolve().parent.parent / "models"
pytestmark = pytest.mark.skipif(
    not (MODELS / "model_meta.json").exists(), reason="models/ belum disalin"
)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_health_degraded_returns_503(client, monkeypatch):
    import api.main as main_mod

    monkeypatch.setattr(main_mod, "registry", None)
    r = client.get("/health")
    assert r.status_code == 503 and r.json()["status"] == "degraded"


def test_predict_aspect(client):
    r = client.post("/predict-aspect", json={"text": "Rasa biasa aja, harga mahal"})
    body = r.json()
    assert r.status_code == 200
    assert set(body["aspects"]) == {"rasa", "tempat", "harga", "pelayanan"}
    assert body["aspects"]["harga"]["label"] == "negative"


def test_predict_sentiment_mixed_and_min_confidence(client):
    r = client.post(
        "/predict-sentiment",
        json={
            "text": "Baksonya enak banget tapi tempatnya panas",
            "min_confidence": 0.99,
        },
    )
    body = r.json()
    assert r.status_code == 200
    assert body["overall"] in {"positive", "negative", "mixed", "neutral"}
    assert any(a["label"] == "uncertain" for a in body["aspects"].values())


def test_empty_and_short_text_rejected(client):
    for bad in ("   ", "  a  "):
        r = client.post("/predict-aspect", json={"text": bad})
        assert r.status_code == 422 and r.json()["error"] == "validation_error"


def test_invalid_json_returns_clean_422(client):
    r = client.post(
        "/predict-aspect", content="{bad", headers={"Content-Type": "application/json"}
    )
    body = r.json()
    assert r.status_code == 422 and body["error"] == "validation_error"
    assert not body["detail"].startswith(":")


def test_summarize(client):
    r = client.post(
        "/summarize", json={"texts": ["enak banget", "harga mahal", "tempat panas"]}
    )
    assert r.status_code == 200 and r.json()["total_reviews"] == 3


def test_summarize_rejects_blank_item(client):
    r = client.post("/summarize", json={"texts": ["enak banget", "   "]})
    assert r.status_code == 422 and r.json()["error"] == "validation_error"


def test_api_key_auth(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "rahasia")
    r_unauth = client.post("/predict-aspect", json={"text": "Baksonya enak banget"})
    assert r_unauth.status_code == 401
    r_ok = client.post(
        "/predict-aspect",
        json={"text": "Baksonya enak banget"},
        headers={"X-API-Key": "rahasia"},
    )
    assert r_ok.status_code == 200
