"""Extract searchable text and its provenance from private knowledge files."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath, PureWindowsPath
import re
import unicodedata

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class DocumentContentError(ValueError):
    pass


@dataclass(frozen=True)
class Passage:
    text: str
    page_number: int | None = None
    section_title: str | None = None


_MARKDOWN_HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$")
_MARKDOWN_FENCE = re.compile(r"^ {0,3}(?:`{3,}|~{3,})")


def validate_upload(filename: str, content: bytes, limit: int) -> str:
    if (
        not filename
        or len(filename) > 255
        or filename in {".", ".."}
        or PureWindowsPath(filename).name != filename
        or any(ord(char) < 32 or char in ':<>|?*"' for char in filename)
    ):
        raise DocumentContentError("Nom de fichier invalide.")
    if not content or len(content) > limit:
        raise DocumentContentError("Taille de fichier invalide.")

    suffix = PurePath(filename).suffix.lower()
    if suffix == ".pdf" and content.startswith(b"%PDF-"):
        return "pdf"
    if suffix == ".md" and not content.startswith(b"%PDF-"):
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentContentError("Le Markdown doit être encodé en UTF-8.") from exc
        if decoded.strip() and "\x00" not in decoded:
            return "md"
    raise DocumentContentError("Le contenu doit correspondre à un PDF ou à un Markdown UTF-8.")


def clean_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    value = "".join(char for char in value if char in "\n\t" or unicodedata.category(char) != "Cc")
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[^\S\n]+", " ", value)).strip()


def _extract_markdown(content: bytes) -> list[Passage]:
    passages = []
    heading = None
    lines = []
    fence = None
    for line in content.decode("utf-8-sig").splitlines():
        marker = _MARKDOWN_FENCE.match(line)
        if marker:
            delimiter = marker.group().strip()
            if fence is None:
                fence = delimiter
            elif delimiter.startswith(fence) and not line[marker.end():].strip():
                fence = None
            lines.append(line)
            continue
        match = _MARKDOWN_HEADING.match(line) if fence is None else None
        if match is None:
            lines.append(line)
            continue
        if body := clean_text("\n".join(lines)):
            passages.append(Passage(body, section_title=heading))
        heading = clean_text(match[1])[:255]
        lines = [heading]
    if body := clean_text("\n".join(lines)):
        passages.append(Passage(body, section_title=heading))
    return passages


def _extract_pdf(content: bytes, max_pages: int, max_characters: int) -> list[Passage]:
    passages = []
    size = 0
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise DocumentContentError("Le PDF est protégé.")
        if len(reader.pages) > max_pages:
            raise DocumentContentError("Le PDF contient trop de pages.")
        for number, page in enumerate(reader.pages, start=1):
            body = clean_text(page.extract_text() or "")
            size += len(body)
            if size > max_characters:
                raise DocumentContentError("Le document contient trop de texte.")
            if body:
                passages.append(Passage(body, page_number=number))
    except (PyPdfError, RecursionError) as exc:
        raise DocumentContentError("Le PDF est illisible.") from exc
    return passages


def extract_text(
    content: bytes, file_type: str, *, max_pages: int = 200, max_characters: int = 1_000_000
) -> list[Passage]:
    if file_type == "pdf":
        passages = _extract_pdf(content, max_pages, max_characters)
    elif file_type == "md":
        passages = _extract_markdown(content)
    else:
        raise DocumentContentError("Format de document inconnu.")
    if not passages:
        raise DocumentContentError("Aucun texte exploitable. Un PDF scanné peut nécessiter un OCR.")
    if sum(len(part.text) for part in passages) > max_characters:
        raise DocumentContentError("Le document contient trop de texte.")
    return passages
