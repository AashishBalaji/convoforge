"""Intent classification.

A small TF-IDF + logistic-regression classifier. This is deliberately
not a transformer model: Kore.AI-style platforms train bot-specific
intent models from a handful of example phrases per intent, and a
lightweight linear classifier on a word+char n-gram TF-IDF is the
standard, fast-to-retrain approach for that regime (hundreds of
phrases, not millions) -- it retrains in milliseconds whenever a
training phrase is added or edited through the builder API, which a
heavier model would not.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import NotFittedError

FALLBACK_INTENT = "fallback"
DEFAULT_CONFIDENCE_THRESHOLD = 0.35

# Without an explicit "none of the above" class, a classifier trained only
# on real intents is forced to pick the closest one for every input, no
# matter how unrelated -- gibberish still has to land somewhere. These
# generic, topic-free anchor phrases give the model a fallback bucket to
# compete against, so low-signal input can actually score low confidence
# against every real intent instead of winning one by default.
_FALLBACK_ANCHOR_PHRASES = [
    "",
    "asdf",
    "random text",
    "blah blah blah",
    "xyz qux",
    "lorem ipsum dolor",
    "zzz yyy xxx",
]


@dataclass
class IntentPrediction:
    intent: str
    confidence: float
    is_fallback: bool


class IntentClassifier:
    def __init__(self, confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD):
        self.confidence_threshold = confidence_threshold
        self._vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 4),
            min_df=1,
            lowercase=True,
            sublinear_tf=True,
        )
        self._word_vectorizer = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            min_df=1,
            lowercase=True,
        )
        # class_weight="balanced" matters here: real intents can have as
        # few as 2-3 training phrases while the fixed fallback anchor set
        # has 7, and without rebalancing, a small real intent gets
        # outvoted by the anchors on an exact match from its own
        # training data.
        self._clf = LogisticRegression(max_iter=1000, class_weight="balanced")
        self._fitted = False
        self._classes: List[str] = []

    def fit(self, examples: List[Tuple[str, str]]) -> None:
        """examples: list of (text, intent_name) pairs."""
        if not examples:
            self._fitted = False
            return
        texts = [t for t, _ in examples]
        labels = [i for _, i in examples]

        # Always give the model an explicit fallback bucket (see
        # _FALLBACK_ANCHOR_PHRASES above), not just when there's a single
        # real intent -- out-of-scope detection matters just as much with
        # several intents registered.
        texts = texts + list(_FALLBACK_ANCHOR_PHRASES)
        labels = labels + [FALLBACK_INTENT] * len(_FALLBACK_ANCHOR_PHRASES)
        char_X = self._vectorizer.fit_transform(texts)
        word_X = self._word_vectorizer.fit_transform(texts)
        from scipy.sparse import hstack

        X = hstack([char_X, word_X])
        self._clf.fit(X, labels)
        self._classes = list(self._clf.classes_)
        self._fitted = True

    def _transform(self, text: str):
        from scipy.sparse import hstack

        char_X = self._vectorizer.transform([text])
        word_X = self._word_vectorizer.transform([text])
        return hstack([char_X, word_X])

    def predict(self, text: str) -> IntentPrediction:
        if not self._fitted:
            return IntentPrediction(FALLBACK_INTENT, 0.0, True)
        try:
            X = self._transform(text)
            proba = self._clf.predict_proba(X)[0]
        except NotFittedError:
            return IntentPrediction(FALLBACK_INTENT, 0.0, True)

        best_idx = proba.argmax()
        intent = self._classes[best_idx]
        confidence = float(proba[best_idx])

        if intent == FALLBACK_INTENT or confidence < self.confidence_threshold:
            return IntentPrediction(FALLBACK_INTENT, confidence, True)
        return IntentPrediction(intent, confidence, False)
