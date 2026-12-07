"""Generate public synthetic fixtures for the Windows portable smoke tests."""

import argparse
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle


def technical(path):
    pdf = Canvas(str(path))
    for page in range(1, 3):
        pdf.setFont("Helvetica", 14)
        pdf.drawString(72, 750, "Pump assembly maintenance")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(72, 720, "Replace the damaged pump before starting the machine.")
        rows = [["Component", "Dimension", "Tolerance", "Standard"],
                ["Pump housing", "12.5 mm", "±0.1 mm", "ISO 2768"],
                ["Steel shaft", "25 mm", "±0.2 mm", "DIN 6885"]]
        table = Table(rows, colWidths=[140, 80, 90, 90])
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.black)]))
        table.wrapOn(pdf, 400, 180)
        table.drawOn(pdf, 72, 600)
        pdf.drawString(72, 550, f"Keep the installation area clean. Inspection {page}.")
        pdf.showPage()
    pdf.save()


def drawing(path):
    pdf = Canvas(str(path))
    pdf.setFont("Helvetica", 14)
    pdf.drawString(72, 750, "Pump cover drawing")
    pdf.rect(140, 420, 290, 180)
    pdf.circle(220, 510, 16)
    pdf.circle(350, 510, 16)
    pdf.line(140, 410, 140, 370)
    pdf.line(430, 410, 430, 370)
    pdf.line(140, 380, 430, 380)
    pdf.drawString(240, 390, "120 mm ±0.1 mm")
    pdf.drawString(72, 300, "Remove all sharp edges before installation.")
    pdf.drawString(72, 270, "Material: S355. Tolerances: ISO 2768.")
    pdf.save()


def scan(path):
    image = Image.new("RGB", (1700, 2200), "white")
    canvas = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 50)
    for index, text in enumerate((
        "Pump maintenance instructions",
        "Replace the pump before restarting the machine.",
        "Check the mounting surface and remove debris.",
        "Dimension: 12.5 mm. Tolerance: ±0.1 mm.",
        "Reference standard: ISO 2768.",
    )):
        canvas.text((110, 150 + 110 * index), text, fill="black", font=font)
    pdf = Canvas(str(path))
    width, height = pdf._pagesize
    pdf.drawImage(ImageReader(image), 0, 0, width, height)
    pdf.save()


def verify(folder, document):
    expected = {
        "technical": ("12.5 mm", "±0.1 mm", "ISO 2768", "DIN 6885"),
        "drawing": ("120 mm", "±0.1 mm", "S355", "ISO 2768"),
        "scan": ("12.5 mm", "±0.1 mm", "ISO 2768"),
    }
    for name, tokens in expected.items():
        if document and name != document:
            continue
        extension = "docx" if name == "scan" else "pdf"
        outputs = list((folder / "data" / name).rglob(f"*.pl.{extension}"))
        if len(outputs) != 1:
            raise ValueError(f"{name}: expected one {extension}, found {len(outputs)}")
        if extension == "docx":
            with ZipFile(outputs[0]) as archive:
                root = ElementTree.fromstring(archive.read("word/document.xml"))
                text = " ".join(node.text or "" for node in root.findall(
                    ".//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        else:
            original = PdfReader(folder / "ci-fixtures" / f"{name}.pdf")
            translated = PdfReader(outputs[0])
            if len(original.pages) != len(translated.pages):
                raise ValueError(f"{name}: page count changed")
            for source, target in zip(original.pages, translated.pages, strict=True):
                if (abs(source.mediabox.width - target.mediabox.width) > 1 or
                        abs(source.mediabox.height - target.mediabox.height) > 1):
                    raise ValueError(f"{name}: page size changed")
            text = " ".join(page.extract_text() for page in translated.pages)
        normalized = " ".join(text.split())
        missing = [token for token in tokens if token not in normalized]
        if missing or "pomp" not in normalized.casefold():
            raise ValueError(f"{name}: missing protected tokens {missing} or Polish pump terminology")
        print(f"{name}: {extension}, protected text and Polish terminology verified")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--document", choices=("technical", "drawing", "scan"))
    args = parser.parse_args()
    folder = args.directory
    if args.verify:
        verify(folder, args.document)
        return
    folder.mkdir(parents=True, exist_ok=True)
    technical(folder / "technical.pdf")
    drawing(folder / "drawing.pdf")
    scan(folder / "scan.pdf")


if __name__ == "__main__":
    main()
