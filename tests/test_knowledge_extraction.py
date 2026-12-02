from io import BytesIO

from pypdf import PdfWriter
import pytest

from app.ai.retrieval.extraction import DocumentContentError, extract_text, validate_upload


def test_markdown_extraction_keeps_sections_and_accents():
    content = "Préface\r\n\r\n# Remboursements\nCrédité\t sous cinq jours.".encode()
    assert validate_upload("help.md", content, 1024) == "md"
    parts = extract_text(content, "md")
    assert [part.section_title for part in parts] == [None, "Remboursements"]
    assert parts[-1].text == "Remboursements\nCrédité sous cinq jours."


@pytest.mark.parametrize("filename", ["../help.md", "C:\\help.md", "help.md:stream", "help.exe"])
def test_unsafe_document_name_is_rejected(filename):
    with pytest.raises(DocumentContentError):
        validate_upload(filename, b"text", 1024)


def test_pdf_without_a_text_layer_is_rejected():
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    stream = BytesIO()
    writer.write(stream)
    with pytest.raises(DocumentContentError, match="OCR"):
        extract_text(stream.getvalue(), "pdf")


def test_chunking_covers_long_passage_and_preserves_provenance():
    import re

    from app.ai.retrieval.chunking import chunk_passages
    from app.ai.retrieval.extraction import Passage

    def tokenizer(text, **_options):
        return {"offset_mapping": [match.span() for match in re.finditer(r"\S+", text)]}

    words = [f"mot{i}" for i in range(60)]
    chunks = chunk_passages(
        [Passage(" ".join(words), page_number=3, section_title="FAQ")],
        tokenizer, max_tokens=12, overlap=3,
    )
    assert {word for chunk in chunks for word in chunk.text.split()} == set(words)
    assert chunks[0].text.split()[-3:] == chunks[1].text.split()[:3]
    assert all(chunk.token_count <= 12 for chunk in chunks)
    assert all(chunk.page_number == 3 and chunk.section_title == "FAQ" for chunk in chunks)


def test_storage_isolates_organizations_and_limits_reads(tmp_path):
    from app.ai.retrieval.storage import KnowledgeStorage

    storage = KnowledgeStorage(tmp_path)
    key = storage.save(1, "md", b"# Documentation")
    assert storage.read(1, key, 100) == b"# Documentation"
    with pytest.raises(FileNotFoundError):
        storage.read(2, key, 100)
    with pytest.raises(ValueError, match="taille"):
        storage.read(1, key, 1)
    with pytest.raises(ValueError, match="stockage"):
        storage.read(1, "../secrets", 100)
    storage.remove(1, key)
    with pytest.raises(FileNotFoundError):
        storage.read(1, key, 100)


def test_tfidf_baseline_ranks_matching_passages_and_returns_no_result_for_unknown_terms():
    from app.ai.retrieval.tfidf import rank_passages

    passages = ["Les remboursements prennent cinq jours.", "Un colis peut être livré le samedi."]
    assert rank_passages("délai de remboursement", passages)[0][0] == 0
    assert rank_passages("xyzxyz", passages) == []
