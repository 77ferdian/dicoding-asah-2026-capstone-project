"""Preprocessing teks: SALINAN LOGIKA NOTEBOOK (clean_text + stem_text).

Semua kamus dibaca dari models/preprocess_config.json hasil ekspor notebook,
supaya teks di API diproses persis sama dengan saat training.
Jika logika di notebook diubah, ubah juga file ini lalu ekspor ulang config.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = BASE_DIR / "models" / "preprocess_config.json"

pattern_url = re.compile(r"https?://\S+|www\.\S+")
pattern_handles = re.compile(r"[@#]\w+")
pattern_letters_only = re.compile(r"[^a-z\s]")
pattern_whitespace = re.compile(r"\s+")
pattern_repeating_chars = re.compile(r"([a-z])\1{2,}")
pattern_rating_aspect = re.compile(
    r"([a-z]+)\s*:\s*(\d{1,2})\s*/\s*(\d{1,2})(?!\d)", re.IGNORECASE
)
pattern_emoji_mod = re.compile("[\ufe0f\u200d\U0001f3fb-\U0001f3ff]")
pattern_emoji_any = re.compile(
    "[\U0001f300-\U0001faff\U00002600-\U000027bf\U0001f000-\U0001f2ff]"
)
pattern_star = re.compile(r"[⭐★]+")
pattern_price = re.compile(
    r"\b(?:rp\.?\s?\d[\d.,]*(?:\s?(?:rb|ribu|k)\b)?|\d+(?:[.,]\d+)?\s?(?:rb|ribu|k)\b)",
    re.IGNORECASE,
)
pattern_wait = re.compile(
    r"\b(?:antri|antre|ngantri|nunggu|menunggu|tunggu)\w*\s*"
    r"(?:sekitar|kurang lebih|sampai|±)?\s*\d+\s*(?:menit|mnt|jam)\b",
    re.IGNORECASE,
)
pattern_redup = re.compile(r"\b([a-z]{2,})2\b")


class TextPreprocessor:
    def __init__(self, config: dict):
        self.phrase_dict = config["phrase_dict"]
        self.slang_dict = config["slang_dict"]
        self.stem_dict = config["stem_dict"]
        self.stopwords = set(config["stopwords"])
        self.negation_words = set(config["negation_words"])
        self.protected_words = set(config["protected_words"])
        self.valid_aspects = set(config["valid_aspects"])
        self.min_word_len = config["min_word_len"]
        self.stemmer = None
        if config.get("use_sastrawi"):
            from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

            self.stemmer = StemmerFactory().create_stemmer()
        self._stem_word = lru_cache(maxsize=10000)(self._stem_word_uncached)

    @classmethod
    def from_file(cls, path=DEFAULT_CONFIG):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    # ---- cleaning ----
    def _remove_rating_aspects(self, text):
        return pattern_rating_aspect.sub(
            lambda m: " " if m.group(1).lower() in self.valid_aspects else m.group(0),
            text,
        )

    def _apply_phrases(self, text):
        for phrase, repl in self.phrase_dict.items():
            text = re.sub(rf"\b{re.escape(phrase)}\b", repl, text)
        return text

    def _merge_negations(self, tokens):
        out, i = [], 0
        while i < len(tokens):
            can_merge = (
                tokens[i] in self.negation_words
                and i + 1 < len(tokens)
                and "_" not in tokens[i + 1]
                and tokens[i + 1] not in self.negation_words
            )
            if can_merge:
                out.append(f"{tokens[i]}_{tokens[i + 1]}")
                i += 2
            else:
                out.append(tokens[i])
                i += 1
        return out

    def clean_text(self, text):
        if not isinstance(text, str):
            return ""
        text = self._remove_rating_aspects(text)
        text = pattern_star.sub(" ", text)
        text = pattern_emoji_mod.sub("", text)
        text = pattern_emoji_any.sub(" ", text)
        text = text.lower()
        text = self._apply_phrases(text)
        text = pattern_url.sub(" ", text)
        text = pattern_handles.sub(" ", text)
        text = pattern_price.sub(" ", text)
        text = pattern_wait.sub(" ", text)
        text = pattern_redup.sub(r"\1 \1", text)
        text = pattern_letters_only.sub(" ", text)
        text = pattern_repeating_chars.sub(r"\1", text)
        tokens = pattern_whitespace.sub(" ", text).split()
        tokens = [w for t in tokens for w in self.slang_dict.get(t, t).split()]
        tokens = self._merge_negations(tokens)
        tokens = [t for t in tokens if t not in self.stopwords]
        return " ".join(tokens)

    # ---- stemming ----
    def _stem_word_uncached(self, word):
        if word in self.protected_words:
            return word
        if word in self.stem_dict:
            return self.stem_dict[word]
        if self.stemmer is not None and len(word) >= self.min_word_len:
            return self.stemmer.stem(word)
        return word

    def _stem_token(self, token):
        prefix, sep, rest = token.partition("_")
        if not sep:
            return self._stem_word(token)
        if prefix in self.negation_words and rest:
            return f"{prefix}_{self._stem_word(rest)}"
        return token

    def stem_text(self, text):
        if not isinstance(text, str):
            return ""
        return " ".join(self._stem_token(t) for t in text.split())

    def preprocess(self, text):
        """clean_text -> stem_text, sama persis dengan kolom text_drop_special."""
        return self.stem_text(self.clean_text(text))
