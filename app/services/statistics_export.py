"""Bounded downloads generated from the same validated payload as the JSON API."""
import csv
from io import BytesIO, StringIO
from itertools import islice
from unicodedata import category, normalize
from xml.sax.saxutils import escape

from fastapi import Response

from app.services.subscription_service import now_utc, problem


MAX_ROWS = 3000
MAX_BYTES = 2 * 1024 * 1024


def flatten(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, (*path, str(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value, 1):
            yield from flatten(item, (*path, str(index)))
    else:
        yield " / ".join(path), value


def csv_cell(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        return value
    leading = next((char for char in value if not char.isspace() and category(char) not in {"Cc", "Cf"}), "")
    if normalize("NFKC", leading) in {"=", "+", "-", "@"} or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def pdf_text(value):
    text = normalize("NFC", str(value))
    # ReportLab's built-in Helvetica uses WinAnsi. Use an explicit fallback for
    # unsupported characters and strip control/format codes before XML escaping.
    clean = "".join(" " if category(char) in {"Cc", "Cf"} else char for char in text[:500])
    return escape(clean.encode("cp1252", errors="replace").decode("cp1252"))


def pdf_bytes(title, metadata, rows):
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_RIGHT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
    except ImportError as error:
        raise problem("pdf_unavailable", "Le moteur PDF est indisponible.", 503) from error

    output = BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("A4Title", parent=styles["Title"], alignment=0, fontSize=23,
                                 leading=28, textColor=colors.HexColor("#142C46"))
    body = ParagraphStyle("A4Cell", parent=styles["BodyText"], fontSize=9, leading=12,
                          splitLongWords=True, textColor=colors.HexColor("#142C46"))
    number = ParagraphStyle("A4Value", parent=body, alignment=TA_RIGHT)
    header = ParagraphStyle("A4Header", parent=body, fontName="Helvetica-Bold", textColor=colors.white)

    def paragraph(value, style=body):
        text = "Indisponible" if value is None else str(value)
        return Paragraph(pdf_text(text), style)

    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=53, bottomMargin=45,
                            title=title, author="HelpDesk IA")
    data = [[paragraph("Indicateur", header), paragraph("Valeur", header)]]
    data.extend([paragraph(key), paragraph(value, number)] for key, value in rows)
    table = LongTable(data, colWidths=[doc.width * .64, doc.width * .36], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#234769")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), (colors.white, colors.HexColor("#EDF3F8"))),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))

    def frame(canvas, page):
        width, height = A4
        canvas.setFillColor(colors.HexColor("#234769"))
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(42, height - 29, "HELPDESK IA")
        canvas.setStrokeColor(colors.HexColor("#B9CADB"))
        canvas.line(42, height - 36, width - 42, height - 36)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(42, 25, "HelpDesk IA")
        canvas.drawRightString(width - 42, 25, f"Page {page.page}")

    story = [paragraph(title, title_style)]
    story.extend(paragraph(line) for line in metadata)
    story += [Spacer(1, 16), table]
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return output.getvalue()


def attachment(content, filename, media_type):
    if len(content) > MAX_BYTES:
        raise problem("export_too_large", "Réduisez la période de l’export.", 422)
    return Response(content, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "private, no-store",
    })


def export_statistics(payload, kind, title, scope, filename):
    rows = list(islice(flatten(payload.model_dump()), MAX_ROWS + 1))
    if len(rows) > MAX_ROWS:
        raise problem("export_too_large", "Réduisez la période de l’export.", 422)
    date_string = now_utc().isoformat(timespec="seconds")
    period = f"{payload.window.start} au {payload.window.end} (fin exclue, UTC)"
    metadata = [f"Période : {period}", f"Périmètre : {scope}", f"Généré le : {date_string}"]
    if kind == "pdf":
        return attachment(pdf_bytes(title, metadata, rows), f"{filename}.pdf", "application/pdf")
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Indicateur", "Valeur"])
    for row in [("Titre", title), ("Période", period), ("Périmètre", scope), ("Généré le", date_string), *rows]:
        writer.writerow([csv_cell(value) for value in row])
    return attachment(buffer.getvalue().encode("utf-8-sig"), f"{filename}.csv", "text/csv")


def payment_receipt(data, payment_id):
    metadata = ["Paiement simulé dans le cadre d'un projet académique.",
                f"Généré le : {now_utc().isoformat(timespec='seconds')}"]
    return attachment(pdf_bytes("Reçu de paiement simulé", metadata, data.items()),
                      f"recu-simule-{payment_id}.pdf", "application/pdf")
