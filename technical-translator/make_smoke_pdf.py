"""Generate a small PDF with a real text layer for the frozen executable."""
import sys

from pypdf import PdfWriter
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
writer.write(sys.argv[1])
