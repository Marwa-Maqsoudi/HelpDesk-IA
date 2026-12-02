"""Evaluate local semantic and TF-IDF retrieval on the fictional corpus."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np

from app.ai.retrieval.chunking import chunk_passages
from app.ai.retrieval.embeddings import encode_texts, load_embedder
from app.ai.retrieval.extraction import extract_text
from app.ai.retrieval.tfidf import rank_passages


def matches(record: dict, entry: tuple[str, str]) -> bool:
    filename, passage = entry
    expected = " ".join(record["expected_passage"].split())
    return filename == record["expected_document"] and expected in " ".join(passage.split())


def metrics(ranks: list[int], elapsed_ms: list[float]) -> dict:
    return {
        "examples": len(ranks),
        **{f"hit_rate@{k}": mean(0 < rank <= k for rank in ranks) for k in (1, 3, 5)},
        "mrr@5": mean(1 / rank if rank else 0 for rank in ranks),
        "mean_latency_ms": mean(elapsed_ms),
    }


def evaluate(corpus_dir: Path, model_dir: Path | None, threshold: float) -> dict:
    model = load_embedder(model_dir) if model_dir is not None else None
    maximum = 0
    if model is not None:
        capacity = model.max_seq_length - model.tokenizer.num_special_tokens_to_add(pair=False)
        if capacity < 8:
            raise ValueError("La fenêtre du modèle est trop courte.")
        maximum = min(capacity, 112)
    collection = defaultdict(list)
    with (corpus_dir / "questions.csv").open(encoding="utf-8", newline="") as stream:
        records = list(csv.DictReader(stream))

    for organization, filename in sorted({
        (row["organization"], row["expected_document"]) for row in records
    }):
        path = corpus_dir / organization / filename
        passages = extract_text(path.read_bytes(), path.suffix[1:])
        fragments = (
            chunk_passages(passages, model.tokenizer, max_tokens=maximum, overlap=min(20, maximum // 4))
            if model is not None else passages
        )
        collection[organization].extend((filename, fragment.text) for fragment in fragments)

    texts = {org: [text for _, text in entries] for org, entries in collection.items()}
    vectors = (
        {org: np.asarray(encode_texts(model, passages)) for org, passages in texts.items()}
        if model is not None else {}
    )
    results = defaultdict(lambda: ([], []))
    for row in records:
        org, query = row["organization"], row["question"]
        comparisons = []
        if model is not None:
            start = perf_counter()
            query_vector = encode_texts(model, [query])[0]
            scores = vectors[org] @ query_vector
            indices = [i for i in np.argsort(-scores, kind="stable")[:5] if scores[i] >= threshold]
            comparisons.append(("semantic", indices, (perf_counter() - start) * 1000))

        start = perf_counter()
        ranked = rank_passages(query, texts[org], limit=5)
        comparisons.append(("tfidf", [index for index, _ in ranked], (perf_counter() - start) * 1000))
        for name, ordered, elapsed in comparisons:
            rank = next(
                (position for position, idx in enumerate(ordered, 1) if matches(row, collection[org][idx])),
                0,
            )
            ranks, times = results[row["split"], name]
            ranks.append(rank)
            times.append(elapsed)

    negative_results = []
    if model is not None:
        with (corpus_dir / "questions_sans_reponse.csv").open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                vector = encode_texts(model, [row["question"]])[0]
                top_score = float(max(vectors[row["organization"]] @ vector))
                negative_results.append(row | {"top_score": top_score, "abstained": top_score < threshold})

    return {
        "min_score": threshold if model is not None else None,
        "splits": {
            split: {name: metrics(*results[split, name]) for name in (("semantic", "tfidf") if model is not None else ("tfidf",))}
            for split in sorted({row["split"] for row in records})
        },
        "negative_cases": negative_results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("data/demo/generated"))
    parser.add_argument("--model", type=Path, default=Path("data/models/minilm"))
    parser.add_argument("--min-score", type=float, default=0.45)
    parser.add_argument("--tfidf-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.corpus, None if args.tfidf_only else args.model, args.min_score), ensure_ascii=False, indent=2))
