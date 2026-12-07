"""Generate public synthetic fixtures for the Windows portable smoke tests."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory
    folder.mkdir(parents=True, exist_ok=True)
    technical(folder / "technical.pdf")
    drawing(folder / "drawing.pdf")
    scan(folder / "scan.pdf")


if __name__ == "__main__":
    main()
