"""Intent router berbasis pola kata kunci untuk chatbot Lintang Bakso.

4 intent:
- `tanya_sentimen`
- `minta_saran_bisnis`
- `analisis_kompetitor`
- `di_luar_konteks` (tolak sopan)

Tambahan:
- `greeting`  : sapaan murni
- `help`      : permintaan bantuan/kemampuan chatbot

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
GREETING = "greeting"
HELP = "help"
CLARIFICATION = "clarification"

INTENTS = (
    IN_TANYA_SENTIMEN,
    IN_MINTA_SARAN_BISNIS,
    IN_ANALISIS_KOMPETITOR,
    DI_LUAR_KONTEKS,
    GREETING,
    HELP,
    CLARIFICATION,
)

CLARIFICATION_MESSAGE = (
    "Maaf, pertanyaannya terlalu singkat. Maksud Anda:\n"
    "1. Sentimen harga Lintang Bakso?\n"
    "2. Perbandingan harga dengan kompetitor?\n"
    "3. Lainnya — silakan tulis pertanyaan lengkap."
)

# Pola pertanyaan lanjutan yang terlalu pendek
_AMBIGUOUS_PREFIX = r"^(?:kalau|lalu|terus|selanjutnya|yang\s+itu|maksud(?:nya)?|bukan\s+itu|memang\s+itu)"
_AMBIGUOUS_FULL = {
    "lalu",
    "lalu?",
    "terus?",
    "selanjutnya",
    "selanjutnya?",
}

# Pola sapaan (case-insensitive)
_GREETING_PATTERNS = [
    r"\bhalo\b",
    r"\bhallo\b",
    r"\bhai\b",
    r"\bhei\b",
    r"\bhello\b",
    r"\bpermisi\b",
    r"\bpunten\b",
    r"\bselamat\s+pagi\b",
    r"\bselamat\s+siang\b",
    r"\bselamat\s+sore\b",
    r"\bselamat\s+malam\b",
    r"assalamu'?alaikum(?:\s+warahmatullahi\s+wabarakatuh)?",
    r"\bwaalaikumsalam\b",
    r"\bsalam\s+sejahtera\b",
    r"\bsalam\b",
    r"\bapa\s+kabar\b",
]

# Panggilan singkat yang sering menyertai sapaan
_CALL_PATTERN = r"\b(?:kak|kakak|min|admin|mas|mbak|bos|bro|sis|sista|bang|pak|bu|teman|teman-teman|semua|semuanya|guys)\b"

# Pola permintaan bantuan
_HELP_PATTERNS = [
    r"\bbantuan\b",
    r"\bhelp\b",
    r"bisa\s+apa\s+saja",
    r"apa\s+saja\s+yang\s+bisa",
    r"cara\s+pakai",
    r"cara\s+menggunakan",
    r"contoh\s+pertanyaan",
    r"kemampuan",
    r"fitur",
    r"apa\s+saja\s+fitur",
    r"gimana\s+cara\s+pakai",
]

def _strip_phrases(text: str, patterns: list[str]) -> str:
    out = text
    for p in patterns:
        out = re.sub(p, " ", out, flags=re.IGNORECASE)
    return out.strip()

def _has_intent_context(text: str) -> bool:
    """Cek apakah teks mengandung kata kunci intent in-konteks."""
    return (
        _matches(_SENTIMEN_PATTERNS, text)
        or _matches(_MINTA_SARAN_PATTERNS, text)
        or _matches(_KOMPETITOR_PATTERNS, text)
        or _matches(_IN_CONTEXT_PATTERNS, text)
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


def is_greeting(question: str) -> bool:
    """True jika `question` adalah sapaan murni (atau sapaan + panggilan), tanpa pertanyaan nyata."""
    if not isinstance(question, str):
        return False
    text = question.strip().lower()
    if not text:
        return False
    remaining = _strip_phrases(text, _GREETING_PATTERNS)
    remaining = _strip_phrases(remaining, [_CALL_PATTERN])
    # Jika masih ada sisa kata setelah dihapus sapaan+panggilan => bukan greeting murni
    return not remaining.strip(" .,!?\n\t")


def is_help_request(question: str) -> bool:
    """True jika `question` meminta bantuan/kemampuan chatbot, bukan pertanyaan bisnis nyata."""
    if not isinstance(question, str):
        return False
    text = question.strip().lower()
    if not text:
        return False
    # Harus cocok pola bantuan DAN tidak mengandung pola intent in-konteks
    if not _matches(_HELP_PATTERNS, text):
        return False
    return not _has_intent_context(text)


def is_ambiguous(question: str) -> bool:
    """Deteksi pertanyaan lanjutan yang terlalu pendek untuk diklasifikasi.

    Pertanyaan lengkap (mis. menyebut Lintang Bakso atau kompetitor) tidak
    dianggap ambigu. Sapaan murni dan pertanyaan bantuan juga tidak.
    """
    if not isinstance(question, str):
        return False
    raw = question.strip()
    if not raw:
        return False
    if is_greeting(raw) or is_help_request(raw):
        return False
    text = raw.lower()
    if _is_ooc(text):
        return False
    # Jika ada sapaan di awal, abaikan sebelum mengecek sisa pertanyaan
    text = _strip_phrases(text, _GREETING_PATTERNS).strip()
    if not text:
        return False
    # Hitung token setelah punctuation dibuang
    tokens = re.findall(r"\w+", text)
    if len(tokens) > 6:
        return False
    if re.search(r"lintang\s+bakso|bakso\s+lintang", text):
        return False
    if re.search(r"mas\s+roy|pak\s+djo|cak\s+bejo|solo\s+roso", text):
        return False
    # Harus cocok prefix kata kunci ambigu
    if re.search(_AMBIGUOUS_PREFIX, text):
        return True
    if text.rstrip(" ?.").lower() in _AMBIGUOUS_FULL:
        return True
    # Sisa pendek seperti `kalau harganya` / `kalau pelayanannya`
    return bool(len(tokens) <= 4 and re.search(r"^kalau\s+\w+", text))


def infer_aspect(question: str) -> str | None:
    """Infer aspek sederhana dari pertanyaan."""
    text = (question or "").lower()
    for aspect, pattern in _ASPECT_PATTERNS:
        if re.search(pattern, text):
            return aspect
    return None
