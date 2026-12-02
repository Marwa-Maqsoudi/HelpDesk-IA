"""Load a local, CPU-only sentence encoder for document and query vectors."""

from functools import lru_cache
from pathlib import Path

import numpy as np


EMBEDDING_DIMENSION = 384


class EmbeddingUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_embedder(model_directory: Path):
    if not model_directory.is_dir():
        raise EmbeddingUnavailable("Le modèle d'embedding local est introuvable.")
    try:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(
            str(model_directory.resolve()), device="cpu", local_files_only=True,
            trust_remote_code=False,
        )
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        raise EmbeddingUnavailable("Impossible de charger le modèle d'embedding local.") from exc

    if model.get_sentence_embedding_dimension() != EMBEDDING_DIMENSION:
        raise EmbeddingUnavailable("Le modèle doit produire des vecteurs de dimension 384.")
    if not getattr(model.tokenizer, "is_fast", False):
        raise EmbeddingUnavailable("Le tokenizer doit fournir les positions des tokens.")
    return model


def encode_texts(model, texts: list[str], *, batch_size: int = 16) -> list[list[float]]:
    if not texts:
        return []
    if any(not text.strip() for text in texts):
        raise ValueError("Le modèle d'embedding exige des textes non vides.")
    matrix = np.asarray(model.encode(
        texts, batch_size=batch_size, normalize_embeddings=True,
        convert_to_numpy=True, show_progress_bar=False,
    ))
    if (
        matrix.shape != (len(texts), EMBEDDING_DIMENSION)
        or not np.isfinite(matrix).all()
        or np.any(np.linalg.norm(matrix, axis=1) == 0)
    ):
        raise ValueError("Le modèle a produit des vecteurs invalides.")
    return matrix.tolist()
