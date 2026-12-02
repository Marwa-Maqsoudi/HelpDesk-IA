"""Divide passages into windows compatible with an embedding tokenizer."""

from dataclasses import dataclass
import re
from typing import Protocol

from app.ai.retrieval.extraction import Passage


class OffsetTokenizer(Protocol):
    def __call__(self, text: str, *, return_offsets_mapping: bool, add_special_tokens: bool): ...


@dataclass(frozen=True)
class Chunk:
    text: str
    index: int
    token_count: int
    page_number: int | None
    section_title: str | None


_SENTENCE_END = re.compile(r"[.!?][\"’”»)]*$")


def chunk_passages(
    passages: list[Passage],
    tokenizer: OffsetTokenizer,
    *,
    max_tokens: int = 112,
    overlap: int = 20,
) -> list[Chunk]:
    if max_tokens < 2 or not 0 <= overlap < max_tokens // 2:
        raise ValueError("La taille et le chevauchement des fragments sont invalides.")

    chunks = []
    for passage in passages:
        encoded = tokenizer(passage.text, return_offsets_mapping=True, add_special_tokens=False)
        offsets = [(start, end) for start, end in encoded["offset_mapping"] if end > start]
        start = 0
        while start < len(offsets):
            stop = min(start + max_tokens, len(offsets))
            if stop < len(offsets):
                earliest = start + max(overlap + 1, 3 * max_tokens // 4)
                for candidate in range(stop, earliest - 1, -1):
                    offset_start, offset_end = offsets[candidate - 1]
                    if _SENTENCE_END.search(passage.text[offset_start:offset_end]):
                        stop = candidate
                        break

            first_char = 0 if start == 0 else offsets[start][0]
            last_char = len(passage.text) if stop == len(offsets) else offsets[stop][0]
            text = passage.text[first_char:last_char].strip()
            if text:
                # Re-tokenization can differ at a new boundary (e.g. subwords).
                actual_size = len(tokenizer(
                    text, return_offsets_mapping=True, add_special_tokens=False
                )["offset_mapping"])
                while actual_size > max_tokens and stop > start + 1:
                    stop -= 1
                    text = passage.text[first_char:offsets[stop][0]].strip()
                    actual_size = len(tokenizer(
                        text, return_offsets_mapping=True, add_special_tokens=False
                    )["offset_mapping"])
                if actual_size > max_tokens:
                    raise ValueError("Impossible de découper le texte avec ce tokenizer.")
                chunks.append(Chunk(
                    text, len(chunks), actual_size, passage.page_number, passage.section_title
                ))
            if stop == len(offsets):
                break
            start = max(start + 1, stop - overlap)
    return chunks
