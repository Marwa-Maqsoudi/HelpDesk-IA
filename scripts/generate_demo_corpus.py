"""Generate fictitious support documents and their annotated retrieval cases."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "demo" / "corpus.psv"


def write_pdf(path: Path, organization: str, records: list[dict]) -> None:
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "DocumentBody", fontName="Helvetica", fontSize=11, leading=17,
        alignment=TA_LEFT, textColor=colors.HexColor("#253244"), spaceAfter=12,
    )
    heading = ParagraphStyle(
        "DocumentSection", parent=styles["Heading2"],
        textColor=colors.HexColor("#193d63"), spaceBefore=12, spaceAfter=5,
    )
    document = SimpleDocTemplate(str(path), title=f"{organization} - {path.stem}")
    story = [
        Paragraph(f"{organization} - {path.stem.replace('_', ' ').title()}", styles["Title"]),
        Paragraph("Documentation fictive pour HelpDesk IA", body),
        Spacer(0, 12),
    ]
    for record in records:
        story.extend([
            Paragraph(escape(record["section"]), heading),
            Paragraph(escape(record["answer"]), body),
        ])
    document.build(story)


def build(output: Path) -> None:
    grouped = defaultdict(list)
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="|"))
    for row in rows:
        grouped[row["organization"], row["document"]].append(row)

    for (organization, filename), records in grouped.items():
        folder = output / organization
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / filename
        if path.suffix == ".pdf":
            write_pdf(path, organization, records)
            continue
        body = ["Documentation fictive pour HelpDesk IA"]
        for record in records:
            body.extend([f"## {record['section']}", record["answer"]])
        path.write_text("\n\n".join(body) + "\n", encoding="utf-8")

    fieldnames = [
        "id", "organization", "question", "expected_document", "expected_passage",
        "expected_answer", "language", "split",
    ]
    with (output / "questions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        case_id = 0
        for (organization, filename), records in grouped.items():
            for position, row in enumerate(records):
                case_id += 1
                writer.writerow({
                    "id": case_id, "organization": organization, "question": row["question"],
                    "expected_document": filename, "expected_passage": row["answer"],
                    "expected_answer": row["answer"], "language": row["language"],
                    "split": "calibration" if position == 0 else "evaluation",
                })

    negative = [
        ("ShopEase", "How do I fix activation error TN-212?", "cross_tenant"),
        ("TechNova", "Combien de jours le colis reste-t-il en point relais ?", "cross_tenant"),
        ("ShopEase", "Quels sont les ingrédients du pain de seigle ?", "out_of_scope"),
        ("TechNova", "Can I connect a telescope to the desktop client?", "out_of_scope"),
    ]
    with (output / "questions_sans_reponse.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["organization", "question", "scenario"])
        writer.writerows(negative)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "demo" / "generated")
    build(parser.parse_args().output)
