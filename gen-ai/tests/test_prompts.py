"""Pengujian template prompt terstruktur + few-shot untuk intent generative."""

import pytest

from generative.prompts import render


def test_template_tersedia_untuk_3_intent_in_konteks():
    for intent in ("tanya_sentimen", "minta_saran_bisnis", "analisis_kompetitor"):
        prompt = render(intent, {})
        assert isinstance(prompt, str) and len(prompt) > 50


def test_intent_tidak_dikenal_ditolak():
    with pytest.raises(ValueError):
        render("di_luar_konteks", {})


def test_bahasa_bisnis_dan_output_indonesia():
    for intent in ("tanya_sentimen", "minta_saran_bisnis", "analisis_kompetitor"):
        prompt = render(intent, {}).lower()
        assert "bahasa indonesia" in prompt
        assert "pemilik" in prompt or "umkm" in prompt or "bisnis" in prompt


def test_few_shot_minimal_dua_contoh():
    for intent in ("tanya_sentimen", "minta_saran_bisnis", "analisis_kompetitor"):
        prompt = render(intent, {})
        # hitung penanda contoh few-shot
        assert (
            prompt.count("Contoh") >= 2
            or prompt.count("CONTOH") >= 2
            or prompt.count("contoh") >= 2
        )


def test_few_shot_gaya_pemilik_santai():
    prompt = render("tanya_sentimen", {})
    assert any(
        k in prompt.lower()
        for k in ("gimana", "gimana tren", "apa yang", "kasih", "bagaimana", "gmn")
    )


def test_render_mengisi_konteks():
    prompt = render(
        "tanya_sentimen",
        {
            "question": "Gimana sentimen pelayanan?",
            "statistik": "pelayanan: positive=10, negative=5",
            "evidence": "pelayanan cepat; pelayanan lama",
            "business_name": "Lintang Bakso",
            "aspect": "pelayanan",
            "time_range": "last_month",
        },
    )
    assert "Gimana sentimen pelayanan?" in prompt
    assert "pelayanan: positive=10, negative=5" in prompt
    assert "pelayanan cepat; pelayanan lama" in prompt
    assert "Lintang Bakso" in prompt
    assert "pelayanan" in prompt
    assert "last_month" in prompt


def test_render_konteks_kosong_tidak_crash():
    prompt = render("minta_saran_bisnis", None)
    assert isinstance(prompt, str) and len(prompt) > 50


def test_render_konteks_nilai_aman_dari_kurawal():
    prompt = render("tanya_sentimen", {"question": "x {y} z", "statistik": "a {b} c"})
    assert "x {y} z" in prompt
    assert "a {b} c" in prompt
