"""Fetch only the public SafeTensors model and its tokenizer configuration."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


BASE = "https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c21"
FILES = (
    "1_Pooling/config.json",
    "config.json",
    "config_sentence_transformers.json",
    "model.safetensors",
    "modules.json",
    "sentence_bert_config.json",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
)


def download(target: Path) -> None:
    if target.exists():
        raise ValueError("Choisissez un répertoire de destination encore inexistant.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="minilm-", dir=target.parent) as tmp:
        staging = Path(tmp) / "model"
        _download_files(staging)
        staging.rename(target)


def _download_files(target: Path) -> None:
    for name in FILES:
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(f"{BASE}/{name}", timeout=90) as response, path.open("xb") as stream:
            total = 0
            while chunk := response.read(1_048_576):
                total += len(chunk)
                if total > 500_000_000:
                    raise ValueError("Taille du fichier supérieure à la limite prévue.")
                stream.write(chunk)
        print(name, total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/models/minilm"))
    download(parser.parse_args().output)
