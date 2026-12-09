"""Memuat model hasil ekspor notebook dan menyediakan analyze() / summarize()."""

import json
from collections import Counter
from pathlib import Path

import joblib
import numpy as np

from src.preprocess import TextPreprocessor

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
ASPECTS = ["rasa", "tempat", "harga", "pelayanan"]


class ModelRegistry:
    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        self.meta = json.loads(
            (self.models_dir / "model_meta.json").read_text(encoding="utf-8")
        )
        self.preprocessor = TextPreprocessor.from_file(
            self.models_dir / "preprocess_config.json"
        )
        self.models = {}
        self.classes = {}
        for aspect in ASPECTS:
            info = self.meta[aspect]
            name = info["default_model"]
            entry = info["models"][name]
            model = joblib.load(self.models_dir / entry["file"])
            classes = entry["classes"]
            if (
                hasattr(model, "classes_")
                and [str(c) for c in model.classes_] != classes
            ):
                raise ValueError(
                    f"Kelas model '{aspect}' ({list(model.classes_)}) "
                    f"tidak cocok dengan metadata ({classes})."
                )
            self.models[aspect] = model
            self.classes[aspect] = classes

    @property
    def loaded_aspects(self):
        return list(self.models)

    def _proba(self, aspect, texts):
        """LinearSVC tidak punya predict_proba -> softmax atas decision_function.
        Nilainya SKOR RELATIF, bukan probabilitas terkalibrasi."""
        model = self.models[aspect]
        if hasattr(model, "predict_proba"):
            return model.predict_proba(texts)
        scores = model.decision_function(texts)
        if scores.ndim == 1:
            scores = np.column_stack([-scores, scores])
        exp = np.exp(scores - scores.max(axis=1, keepdims=True))
        return exp / exp.sum(axis=1, keepdims=True)

    def analyze_many(self, reviews, min_confidence=None):
        texts = [self.preprocessor.preprocess(r) for r in reviews]
        per_aspect = {a: self._proba(a, texts) for a in ASPECTS}
        results = []
        for i, review in enumerate(reviews):
            item = {"text": review, "clean_text": texts[i], "aspects": {}}
            for aspect in ASPECTS:
                proba = per_aspect[aspect][i]
                best = int(np.argmax(proba))
                classes = self.classes[aspect]
                label = classes[best]
                confidence = float(proba[best])
                if (
                    min_confidence is not None
                    and label != "not_mentioned"
                    and confidence < min_confidence
                ):
                    label = "uncertain"
                item["aspects"][aspect] = {
                    "label": label,
                    "confidence": round(confidence, 4),
                    "scores": {c: round(float(p), 4) for c, p in zip(classes, proba)},
                }
            results.append(item)
        return results

    def analyze(self, review, min_confidence=None):
        return self.analyze_many([review], min_confidence)[0]

    def summarize(self, reviews, min_confidence=None):
        """Agregat per aspek: jumlah tiap label + % positif dari yang disebut.
        Dipakai nanti sebagai input prompt LLM (statistik -> ringkasan & saran)."""
        results = self.analyze_many(reviews, min_confidence)
        summary = {}
        for aspect in ASPECTS:
            counts = Counter(r["aspects"][aspect]["label"] for r in results)
            positive = counts.get("positive", 0)
            negative = counts.get("negative", 0)
            mentioned = positive + negative
            summary[aspect] = {
                "positive": positive,
                "negative": negative,
                "not_mentioned": counts.get("not_mentioned", 0),
                "uncertain": counts.get("uncertain", 0),
                "positive_share": round(positive / mentioned, 4) if mentioned else None,
            }
        return {"total_reviews": len(reviews), "aspects": summary}
