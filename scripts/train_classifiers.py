"""Train and evaluate Bitext category and intent classifiers on grouped splits."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter
import unicodedata

from joblib import dump
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from scripts.download_bitext import BITEXT_REVISION


SEED = 28
REQUIRED = ("instruction", "category", "intent")


def clean_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def template(text: str) -> str:
    text = re.sub(r"\{\{[^}]+\}\}|\d+", " placeholder ", text.casefold())
    return " ".join(re.findall(r"\w+", text))


def describe(frame: pd.DataFrame) -> dict:
    lengths = frame["instruction"].dropna().str.len()
    grouped = frame.groupby(["category", "intent"]).size()
    return {
        "rows": len(frame),
        "columns": list(frame.columns),
        "missing": frame.isna().sum().to_dict(),
        "duplicate_rows": int(frame.duplicated().sum()),
        "duplicate_instructions": int(frame["instruction"].duplicated().sum()),
        "category_counts": frame["category"].value_counts().to_dict(),
        "intent_counts": frame["intent"].value_counts().to_dict(),
        "category_intent_counts": [
            {"category": category, "intent": intent, "rows": int(count)}
            for (category, intent), count in grouped.items()
        ],
        "instruction_characters": {str(k): float(v) for k, v in lengths.describe().items()},
        "examples": frame.groupby("category")["instruction"].first().to_dict(),
    }


def grouped_examples(frame: pd.DataFrame) -> pd.DataFrame:
    clean = frame[list(REQUIRED)].dropna().copy()
    for col in REQUIRED:
        clean[col] = clean[col].map(clean_text)
    clean = clean[(clean[list(REQUIRED)] != "").all(axis=1)]
    clean["template"] = clean["instruction"].map(template)
    clean = clean[clean["template"] != ""]
    conflicts = clean.groupby("template")["intent"].transform("nunique") > 1
    clean = clean[~conflicts].drop_duplicates("template").reset_index(drop=True)
    if clean.groupby("intent")["category"].nunique().max() != 1:
        raise ValueError("Le référentiel ne possède pas de relation intention–catégorie univoque.")

    groups = np.arange(len(clean))

    def root(index: int) -> int:
        while groups[index] != index:
            groups[index] = groups[groups[index]]
            index = groups[index]
        return index

    # Identical templates are removed above. Group closely related variants
    # across all labels before splitting to reduce template leakage.
    features = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), dtype=np.float32)
    matrix = features.fit_transform(clean["template"])
    neighbors = NearestNeighbors(radius=0.14, metric="cosine", algorithm="brute")
    neighbors.fit(matrix)
    for begin in range(0, matrix.shape[0], 128):
        batch = neighbors.radius_neighbors(matrix[begin:begin + 128], return_distance=False)
        for offset, related in enumerate(batch):
            for index in related:
                if index > begin + offset:
                    groups[root(begin + offset)] = root(index)
    clean["group"] = [root(i) for i in range(len(clean))]
    return clean


def measure(pipeline, frame: pd.DataFrame, target: str) -> dict:
    start = perf_counter()
    predictions = pipeline.predict(frame["instruction"])
    elapsed = perf_counter() - start
    actual = frame[target]
    labels = sorted(set(actual) | set(predictions))
    report = classification_report(actual, predictions, labels=labels, output_dict=True, zero_division=0)
    return {
        "accuracy": accuracy_score(actual, predictions),
        "macro": report["macro avg"],
        "weighted": report["weighted avg"],
        "per_class": {label: report[label] for label in labels},
        "confusion_labels": labels,
        "confusion_matrix": confusion_matrix(actual, predictions, labels=labels).tolist(),
        "batch_inference_ms": 1000 * elapsed,
    }


def train(data_path: Path, output: Path) -> dict:
    raw = pd.read_csv(data_path, dtype="string")
    if not set(REQUIRED).issubset(raw.columns):
        raise ValueError(f"Colonnes requises: {REQUIRED}")
    summary = describe(raw)
    frame = grouped_examples(raw)
    folds = StratifiedGroupKFold(7, shuffle=True, random_state=SEED)
    assignments = [test for _, test in folds.split(frame, frame["intent"], frame["group"])]
    test, validation = assignments[0], assignments[1]
    training = np.concatenate(assignments[2:])
    train_set, valid_set, test_set = frame.iloc[training], frame.iloc[validation], frame.iloc[test]
    if set(train_set["intent"]) != set(frame["intent"]):
        raise ValueError("Le jeu d'entraînement groupé doit couvrir toutes les intentions.")

    output.mkdir(parents=True, exist_ok=True)
    digest = sha256(data_path.read_bytes()).hexdigest()
    version = f"bitext-{BITEXT_REVISION}-{digest[:10]}-v1"
    manifest = {
        "version": version,
        "bitext_revision": BITEXT_REVISION,
        "dataset_sha256": digest,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "scikit_learn": sklearn.__version__,
        "preprocessing": "NFC whitespace, lowercase TF-IDF word 1–2 grams, grouped char distance 0.14",
        "seed": SEED,
        "exploration": summary,
        "split_sizes": {"train": len(train_set), "validation": len(valid_set), "test": len(test_set)},
        "group_count": int(frame["group"].nunique()),
        "intent_to_category": frame.set_index("intent")["category"].to_dict(),
        "models": {},
    }
    for target in ("category", "intent"):
        candidates = {}
        for name, estimator in {
            "logistic": LogisticRegression(max_iter=500, class_weight="balanced", random_state=SEED),
            "svm": LinearSVC(class_weight="balanced", random_state=SEED),
            "naive_bayes": MultinomialNB(alpha=0.2),
        }.items():
            pipeline = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True), estimator)
            start = perf_counter()
            pipeline.fit(train_set["instruction"], train_set[target])
            train_ms = (perf_counter() - start) * 1000
            candidates[name] = (pipeline, measure(pipeline, valid_set, target) | {"train_ms": train_ms})

        best = max(candidates, key=lambda name: candidates[name][1]["macro"]["f1-score"])
        model = candidates[best][0]
        artifact = output / f"{target}.joblib"
        dump(model, artifact, compress=3)
        manifest["models"][target] = {
            "selected": best,
            "validation": {name: candidate[1] for name, candidate in candidates.items()},
            "test": measure(model, test_set, target),
            "artifact_bytes": artifact.stat().st_size,
        }

    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/datasets/bitext-v11.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/models/classification"))
    arguments = parser.parse_args()
    result = train(arguments.data, arguments.output)
    for target, details in result["models"].items():
        print(target, details["selected"], details["test"]["macro"]["f1-score"])
