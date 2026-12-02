"""Classify with locally trained artifacts and conservative bilingual rules."""

import json
from functools import lru_cache
import os
from pathlib import Path
import re
import unicodedata

from joblib import load


LANGUAGE_MARKERS = {
    "fr": set("je vous nous une des les est avec dans mon mes puis quel quelle pouvez comment depuis remboursement commande livraison".split()),
    "en": set("how what when my your the and can could does with this from for have want please refund order shipping where which".split()),
}
URGENCY_RULES = (
    ("critical", "security_or_critical_outage", r"\b(account (?:was )?compromised|compte compromis|ransomware|data breach|fuite de donn[eé]es|(?:outage|panne) (?:totale|affecting everyone)|all users affected|tous les utilisateurs sont bloqu[eé]s)\b"),
    ("high", "blocking_or_time_sensitive", r"\b(service unavailable|service indisponible|production (?:down|en panne)|cannot access|impossible d.acc[eé]der|urgent|urgente|asap)\b"),
    ("medium", "problem_reported", r"\b(error|erreur|problem|probl[eè]me|failed|[ée]chec|refus[eé]|missing|manquant|damaged|endommag[eé])\b"),
)
NEGATION = re.compile(r"\b(?:no|not|never|sans|pas|aucun[e]?)\b(?:\s+\w+){0,4}\s*\Z", re.I)


def normalized_text(subject: str, description: str) -> str:
    return " ".join(unicodedata.normalize("NFC", f"{subject}\n{description}").split())


def detect_language(text: str) -> tuple[str | None, dict[str, int]]:
    words = set(re.findall(r"[^\W\d_]+", text.casefold()))
    scores = {lang: len(words & markers) for lang, markers in LANGUAGE_MARKERS.items()}
    ranked = sorted(scores, key=scores.get, reverse=True)
    first, other = ranked
    if sum(len(word) for word in words) < 12:
        return None, scores
    if scores[other] >= 2 and scores[first] - scores[other] < 2:
        return None, scores

    try:
        from langdetect import DetectorFactory, LangDetectException, detect_langs
    except ImportError:
        return (first if scores[first] >= 2 and scores[first] - scores[other] >= 2 else None), scores

    DetectorFactory.seed = 0
    try:
        results = detect_langs(text)
    except LangDetectException:
        return None, scores
    signal = results[0]
    return (signal.lang if signal.prob >= 0.85 else None), scores


def detect_urgency(text: str) -> tuple[str, str]:
    for level, rule, pattern in URGENCY_RULES:
        for match in re.finditer(pattern, text, re.I):
            if not NEGATION.search(text[max(0, match.start()-50):match.start()]):
                return level, rule
    if "?" in text:
        return "low", "informational_question"
    return "medium", "unspecified"


@lru_cache(maxsize=1)
def load_artifacts(directory: Path):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    # This directory is operator-managed and contains locally trained artifacts.
    import sklearn

    if manifest["scikit_learn"] != sklearn.__version__:
        raise ValueError("Les artefacts nécessitent la version scikit-learn d'entraînement.")
    return manifest, load(directory / "category.joblib"), load(directory / "intent.joblib")


def classify_ticket(subject: str, description: str) -> dict:
    text = normalized_text(subject, description)
    if not text:
        raise ValueError("Le ticket ne contient aucun texte.")
    bounded = text[:12_000]
    language, markers = detect_language(bounded)
    urgency, rule = detect_urgency(bounded)
    result = {
        "language": language, "language_markers": markers, "urgency": urgency,
        "urgency_rule": rule, "category": None, "intent": None,
        "model_version": "rules-v1", "requires_review": True,
        "truncated": len(text) != len(bounded),
        "confidence": {},
    }
    if language != "en":
        return result

    directory = Path(os.environ.get("CLASSIFICATION_MODEL_DIR", "data/models/classification"))
    manifest, category_model, intent_model = load_artifacts(directory)
    category = str(category_model.predict([bounded])[0])
    intent = str(intent_model.predict([bounded])[0])
    result.update(
        category=manifest["intent_to_category"].get(intent, category),
        intent=intent, model_version=manifest["version"], category_model_label=category,
    )
    for label, model in (("category", category_model), ("intent", intent_model)):
        if hasattr(model, "predict_proba"):
            result["confidence"][label] = {
                "type": "uncalibrated_model_score", "value": float(max(model.predict_proba([bounded])[0]))
            }
    return result
