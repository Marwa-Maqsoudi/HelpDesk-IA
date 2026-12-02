"""Download the public Bitext CSV at the documented revision."""

import argparse
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen


BITEXT_REVISION = "430d1a8"
BITEXT_URL = (
    "https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset"
    f"/resolve/{BITEXT_REVISION}/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
)


def download(output: Path) -> None:
    with urlopen(BITEXT_URL, timeout=60) as response:
        content = response.read(30_000_001)
    if len(content) > 30_000_000:
        raise ValueError("Le fichier Bitext dépasse la taille attendue.")
    if b"instruction" not in content[:150] or b"intent" not in content[:150]:
        raise ValueError("Le fichier téléchargé ne correspond pas au CSV attendu.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(content)
    print(f"Bitext {BITEXT_REVISION}: {len(content)} octets, SHA-256 {sha256(content).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/datasets/bitext-v11.csv"))
    download(parser.parse_args().output)
