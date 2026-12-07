"""Generate a small PDF with a real text layer for the frozen executable."""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from pypdf import PdfWriter
from test_office import make_fixtures
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

writer = PdfWriter()
for label in ("Pump housing. Width: 12.5 mm.", "Pump shaft. Standard ISO 2768."):
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
    })
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 14 Tf 50 700 Td ({label}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(content)
image = Image.new("RGB", (850, 330), "white")
ImageDraw.Draw(image).text((40, 100), "Pump housing. Width: 12.5 mm.", fill="black",
                           font=ImageFont.truetype("arial.ttf" if sys.platform == "win32" else "DejaVuSans.ttf", 46))
scanned = io.BytesIO()
image.save(scanned, format="PDF")
writer.add_page(PdfReader(scanned).pages[0])
writer.write(sys.argv[1])

make_fixtures(Path(sys.argv[1]).parent)
