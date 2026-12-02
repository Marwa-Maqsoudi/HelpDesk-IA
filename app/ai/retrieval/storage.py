"""Store immutable knowledge uploads outside the public web root."""

from pathlib import Path
import re
from uuid import uuid4


_STORAGE_KEY = re.compile(r"[a-f0-9]{32}\.(pdf|md)")


class KnowledgeStorage:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def _path(self, organization_id: int, key: str) -> Path:
        if organization_id < 1 or not _STORAGE_KEY.fullmatch(key):
            raise ValueError("Référence de stockage invalide.")
        directory = self.root / str(organization_id)
        path = directory / key
        if path.resolve() != path:
            raise ValueError("Référence de stockage invalide.")
        return path

    def save(self, organization_id: int, file_type: str, content: bytes) -> str:
        key = f"{uuid4().hex}.{file_type}"
        path = self._path(organization_id, key)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        stream = path.open("xb")
        try:
            with stream:
                stream.write(content)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return key

    def read(self, organization_id: int, key: str, limit: int) -> bytes:
        with self._path(organization_id, key).open("rb") as stream:
            content = stream.read(limit + 1)
        if not content or len(content) > limit:
            raise ValueError("La taille du fichier stocké est invalide.")
        return content

    def remove(self, organization_id: int, key: str) -> None:
        self._path(organization_id, key).unlink(missing_ok=True)
