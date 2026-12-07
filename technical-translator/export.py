"""Exports derived text and review evidence with source page references."""

import csv
import os
from pathlib import Path
from xml.sax.saxutils import escape


def write_report(path, result):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(("Pozycja" if result.office_digest else "Strona", "Oryginał", "Tłumaczenie", "Zatwierdzono", "Uwagi"))
        for item in result.segments:
            # Keep document content inert when a review CSV is opened in a spreadsheet.
            cells = [
                "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
                for value in (item.original, item.translation)
            ]
            writer.writerow((item.page, *cells, "tak" if item.approved else "nie", " | ".join(item.notes)))
        for number in result.missing:
            writer.writerow((number, "", "", "nie", "Brak tekstu do tłumaczenia"))


def write_pdf(path, result):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    fonts = (
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    )
    font = next((name for name in fonts if name.is_file()), None)
    if font is None:
        raise ValueError("Brak lokalnej czcionki Arial lub DejaVu Sans do eksportu PDF.")
    pdfmetrics.registerFont(TTFont("LinguaPDF", str(font)))
    body = ParagraphStyle("tekst", fontName="LinguaPDF", fontSize=10.5, leading=15,
                          spaceAfter=5, splitLongWords=True)
    heading = ParagraphStyle("strona", parent=body, fontSize=13, spaceBefore=12,
                             spaceAfter=8, keepWithNext=True)
    content = []
    previous = None
    for item in result.segments:
        if item.page != previous:
            location = "Pozycja źródłowa" if result.office_digest else "Strona źródłowa"
            content.append(Paragraph(f"{location} {item.page}", heading))
            previous = item.page
        for line in item.translation.splitlines():
            content.append(Paragraph(escape(line), body) if line.strip() else Spacer(1, 7))
        if item.failed:
            content.append(Paragraph("Brak tłumaczenia fragmentu", body))
        elif item.source_notes or (item.notes and not item.approved):
            content.append(Paragraph("Fragment do sprawdzenia", body))
    for page in result.missing:
        content.append(Paragraph(f"Strona źródłowa {page} — brak tekstu do tłumaczenia", body))
    SimpleDocTemplate(str(path), title="DS Lingua — tłumaczenie").build(content)
