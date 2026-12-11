"""Pengujian `router.is_greeting` dan `router.is_help_request`."""

import pytest

from generative.router import (
    classify_intent,
    is_ambiguous,
    is_greeting,
    is_help_request,
)

GREETINGS = [
    "halo",
    "halo!",
    "hallo",
    "hai",
    "hei",
    "hello",
    "Hello!",
    "permisi",
    "punten",
    "selamat pagi",
    "selamat siang",
    "Selamat siang kak",
    "selamat sore",
    "selamat malam",
    "assalamualaikum",
    "assalamualaikum kak",
    "assalamualaikum min",
    "assalamu'alaikum",
    "assalamualaikum warahmatullahi wabarakatuh",
    "waalaikumsalam",
    "salam",
    "salam sejahtera",
    "apa kabar",
    "halo kak",
    "halo admin",
    "selamat pagi admin",
]

HELP_PATTERNS = [
    "bantuan",
    "help",
    "bisa apa saja?",
    "cara pakai",
    "cara menggunakan",
    "contoh pertanyaan",
    "fitur chatbot ini apa?",
    "apa saja yang bisa",
    "kemampuan",
]

NON_GREETING = [
    "halo, bagaimana sentimen harga?",
    "halo, apa saran untuk promosi?",
    "assalamualaikum, apa saran promosi?",
    "selamat siang, bagaimana sentimen harga?",
    "selamat siang bandingkan dengan Mas Roy",
    "halo, kenapa Mas Roy lebih ramai?",
    "halo kak, apa kabar sentimen harga?",
    "kalau harganya?",
    "bagaimana sentimen pelanggan soal harga?",
    "hi",  # dua karakter; tidak didukung pola greeting
    "",
    "   ",
]


@pytest.mark.parametrize("text", GREETINGS)
def test_is_greeting_positive(text):
    assert is_greeting(text)


@pytest.mark.parametrize("text", NON_GREETING)
def test_is_greeting_negative(text):
    assert not is_greeting(text)


@pytest.mark.parametrize("text", HELP_PATTERNS)
def test_is_help_request_positive(text):
    assert is_help_request(text)


def test_is_help_request_negative():
    assert not is_help_request("halo")
    assert not is_help_request("bagaimana sentimen harga?")
    assert not is_help_request("cara perbaiki pelayanan")
    assert not is_help_request("")


def test_classify_intent_unchanged_4_intent():
    assert classify_intent("halo") == "di_luar_konteks"
    assert classify_intent("bagaimana sentimen harga?") == "tanya_sentimen"


AMBIGUOUS_POSITIVE = [
    "kalau harganya?",
    "kalau harganya",
    "lalu?",
    "lalu",
    "maksudnya yang tadi",
    "maksudnya?",
    "kalau pelayanannya?",
    "kalau rasa?",
    "kalau lokasi?",
]

AMBIGUOUS_NEGATIVE = [
    "kalau harga Lintang Bakso?",
    "kalau harga Mas Roy?",
    "selamat siang",
    "halo",
    "bantuan",
    "bagaimana sentimen harga?",
    "apa saran promosi?",
    "bandingkan dengan Mas Roy?",
    "",
    "   ",
]


@pytest.mark.parametrize("text", AMBIGUOUS_POSITIVE)
def test_is_ambiguous_positive(text):
    assert is_ambiguous(text)


@pytest.mark.parametrize("text", AMBIGUOUS_NEGATIVE)
def test_is_ambiguous_negative(text):
    assert not is_ambiguous(text)
