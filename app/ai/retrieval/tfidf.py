"""Evaluate lexical retrieval with a tenant-specific document collection."""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer


def rank_passages(question: str, passages: list[str], limit: int = 5) -> list[tuple[int, float]]:
    if not question.strip() or not passages:
        return []
    vectorizer = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), strip_accents="unicode", sublinear_tf=True
    )
    try:
        matrix = vectorizer.fit_transform(passages)
    except ValueError:
        return []
    query = vectorizer.transform([question])
    scores = (matrix @ query.T).toarray().ravel()
    indexes = np.argsort(-scores, kind="stable")[:limit]
    return [(int(index), float(scores[index])) for index in indexes if scores[index] > 0]
