"""Intent router berbasis pola kata kunci untuk chatbot Lintang Bakso.

4 intent:
- `tanya_sentimen`
- `minta_saran_bisnis`
- `analisis_kompetitor`
- `di_luar_konteks` (tolak sopan)

Cocok untuk contoh kalimat latih pemilik/staf santai dengan campur singkatan.
"""

from __future__ import annotations

import re

from generative.prompts import (
    IN_ANALISIS_KOMPETITOR,
    IN_MINTA_SARAN_BISNIS,
    IN_TANYA_SENTIMEN,
)

DI_LUAR_KONTEKS = "di_luar_konteks"
INTENTS = (
    IN_TANYA_SENTIMEN,
    IN_MINTA_SARAN_BISNIS,
    IN_ANALISIS_KOMPETITOR,
    DI_LUAR_KONTEKS,
)

# kata kunci di luar konteks -> selalu `di_luar_konteks`
_OOC_PATTERNS = [
    r"\bresep\b",
    r"cara\s+(bikin|membuat|masak)\s+bakso",
    r"bakso\s+enak\s+gimana",
    r"\bpresiden\b",
    r"\bpemilu\b",
    r"\bpolitik\b",
    r"\bcuaca\b",
    r"\bhujan\b",
    r"\bsuhu\b",
    r"kode\s+python",
    r"\bpython\b",
    r"\bjavascript\b",
    r"\bjs\b",
    r"\bsql\b",
    r"\bcoding\b",
    r"\bpemrograman\b",
    r"\bscript\b",
    r"buatkan\s+kode",
    r"\bkode\s+(python|javascript|js|sql)\b",
    r"rekomendasi\s+film",
    r"\bfilm\b",
    r"\bmovie\b",
    r"\bseries\b",
    r"\bnetflix\b",
    r"\bomzet\b",
    r"\bpenjualan\b",
    r"\btransaksi\b",
    r"\bprofit\b",
    r"\brevenue\b",
    r"\bpendapatan\b",
    r"\bberita\b",
    r"\bsejarah\b",
    r"\bpasar\s+saham\b",
    r"\bcrypto\b",
    r"\bsaham\b",
    r"\bkrypto\b",
]

_KOMPETITOR_PATTERNS = [
    r"\bkompetitor\b",
    r"\bbandingkan\b",
    r"\bperbandingan\b",
    r"lebih\s+ramai",
    r"\bkalah\b",
    r"\bunggul\b",
    r"\bkeunggulan\b",
    r"mas\s+roy",
    r"pak\s+djo",
    r"cak\s+bejo",
    r"solo\s+roso",
    r"malang\s+asli",
    r"yang\s+lain",
    r"\bvs\b",
    r"\bversus\b",
    r"bakso\s+mas\b",
    r"dengan\s+yang\s+lain",
    r"dibanding",
    r"dibandingkan",
    r"\bkompetitor\b",
]

_MINTA_SARAN_PATTERNS = [
    r"\bsaran\b",
    r"\brekomendasi\b",
    r"\bstrategi\b",
    r"\bpromosi\b",
    r"\bperbaiki\b",
    r"\bperbaikan\b",
    r"\btingkatkan\b",
    r"\bmeningkatkan\b",
    r"\bpertahankan\b",
    r"\bdipertahankan\b",
    r"\bkurang\b",
    r"\bbiar\b",
    r"\bharus\s+saya\b",
    r"\bharus\s+dilakukan\b",
    r"\bbagaimana\s+cara\b",
    r"\bkasih\s+saran\b",
    r"\bkasih\s+rekomendasi\b",
    r"\bringkasan\s+eksekutif\b",
    r"\btips\b",
    r"\blangkah\b",
    r"\btaktis\b",
    r"\baksi\b",
    r"\btindakan\b",
    r"apa\s+yang\s+harus",
    r"aspek\s+mana\s+yang\s+perlu",
]

_SENTIMEN_PATTERNS = [
    r"\bsentimen\b",
    r"\bkepuasan\b",
    r"\bharga\b",
    r"\bpelayanan\b",
    r"\bpelayan\b",
    r"\brasa\b",
    r"\btempat\b",
    r"\blokasi\b",
    r"\bkeluhan\b",
    r"\bkeluhkan\b",
    r"\bulasan\b",
    r"\breview\b",
    r"\bnegatif\b",
    r"\bpositif\b",
    r"\bpositive\b",
    r"\bnegative\b",
    r"\btren\b",
    r"\bbulan\s+ini\b",
    r"\bpaling\s+sering\b",
    r"\bsering\s+di\w*",
    r"\bdikatakan\b",
    r"\bdibilang\b",
    r"\bpendapat\b",
    r"\baspek\b",
    r"\bporsi\b",
    r"\bkondisi\b",
    r"\bmasukan\b",
    r"\bumpan\b",
    r"\btestimoni\b",
    r"\bcontoh\s+ulasan\b",
    r"\bgimana\b",
    r"\bbagaimana\b",
    r"\bgmn\b",
]

_IN_CONTEXT_PATTERNS = [
    r"lintang\s+bakso",
    r"bakso\s+lintang",
    r"\bbakso\b",
    r"\bmenu\b",
    r"\bharga\b",
    r"\bpelayanan\b",
    r"\brasa\b",
    r"\btempat\b",
    r"\baspek\b",
    r"\bulasan\b",
]

_ASPECT_PATTERNS = [
    ("harga", r"\bharga\b"),
    ("pelayanan", r"\bpelayanan\b|\bpelayan\b"),
    ("rasa", r"\brasa\b|\brasanya\b"),
    ("tempat", r"\btempat\b|\blokasi\b"),
]


def _matches(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


def _is_ooc(text: str) -> bool:
    return _matches(_OOC_PATTERNS, text)


def classify_intent(question: str) -> str:
    """Kembalikan salah satu `INTENTS` untuk `question`."""
    if not isinstance(question, str):
        return DI_LUAR_KONTEKS
    text = question.strip().lower()
    if not text:
        return DI_LUAR_KONTEKS
    if _is_ooc(text):
        return DI_LUAR_KONTEKS
    if _matches(_KOMPETITOR_PATTERNS, text):
        return IN_ANALISIS_KOMPETITOR
    if _matches(_MINTA_SARAN_PATTERNS, text):
        return IN_MINTA_SARAN_BISNIS
    if _matches(_SENTIMEN_PATTERNS, text):
        return IN_TANYA_SENTIMEN
    if _matches(_IN_CONTEXT_PATTERNS, text):
        return IN_TANYA_SENTIMEN
    return DI_LUAR_KONTEKS


def infer_aspect(question: str) -> str | None:
    """Infer aspek sederhana dari pertanyaan."""
    text = (question or "").lower()
    for aspect, pattern in _ASPECT_PATTERNS:
        if re.search(pattern, text):
            return aspect
    return None
