"""Verify text replacements preserve the other parts of a Word/Excel document."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from engine import Segment, translate_file
from office import SHEET, fingerprint, read_office, write_office


def make_fixtures(folder):
    document = Document()
    document.add_paragraph("Pump housing. Width: 12.5 mm.", style="Heading 1")
    mixed = document.add_paragraph("Pump ")
    mixed.add_run("label").bold = True
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Pump shaft. Standard ISO 2768."
    document.save(folder / "fixture.docx")
    workbook = Workbook()
    sheet = workbook.active
    sheet["A1"] = "Pump housing. Width: 12.5 mm."
    sheet["A1"].font = Font(bold=True)
    sheet["B1"] = 12.5
    sheet["C1"] = "=B1*2"
    workbook.save(folder / "fixture.xlsx")


def verify_outputs(folder):
    result = Document(folder / "smoke-export.docx")
    assert result.paragraphs[0].style.name == "Heading 1"
    assert "pomp" in result.paragraphs[0].text.casefold()
    assert result.paragraphs[1].text == "Pump label" and result.paragraphs[1].runs[-1].bold
    assert "ISO 2768" in result.tables[0].cell(0, 0).text
    workbook = load_workbook(folder / "smoke-export.xlsx")
    try:
        sheet = workbook.active
        assert "pomp" in sheet["A1"].value.casefold() and sheet["A1"].font.bold
        assert sheet["B1"].value == 12.5 and sheet["C1"].value == "=B1*2"
    finally:
        workbook.close()


class OfficeTest(unittest.TestCase):
    def test_shared_string_leaves_formula_and_rich_text_untouched(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "shared.xlsx"
            target = source.with_name("translated.xlsx")
            namespace = SHEET[1:-1]
            with ZipFile(source, "w") as archive:
                archive.writestr("xl/worksheets/sheet1.xml", f"""<worksheet xmlns="{namespace}"><sheetData>
                <row><c r="A1" t="s"><v>0</v></c>
                <c r="A2" t="s"><v>1</v></c>
                <c r="A3" t="s"><f>TEXT(A1)</f><v>2</v></c></row></sheetData></worksheet>""")
                archive.writestr("xl/sharedStrings.xml", f"""<sst xmlns="{namespace}">
                <si><t>Pump shaft</t></si><si><r><t>Styled</t></r></si>
                <si><t>Formula text</t></si></sst>""")
            self.assertEqual(read_office(source), ["Pump shaft"])
            write_office(source, target, [Segment(1, "Pump shaft", "Wał pompy", ())], fingerprint(source))
            self.assertEqual(read_office(target), ["Wał pompy"])
            with ZipFile(source) as original, ZipFile(target) as modified:
                self.assertEqual(original.read("xl/worksheets/sheet1.xml"), modified.read("xl/worksheets/sheet1.xml"))
                self.assertIn(b"Formula text", modified.read("xl/sharedStrings.xml"))

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            make_fixtures(folder)
            for extension, changed_part in ((".docx", "word/document.xml"), (".xlsx", "xl/worksheets/sheet1.xml")):
                source = folder / ("fixture" + extension)
                output = folder / ("smoke-export" + extension)
                with patch("engine.translate_segment", side_effect=lambda text, *_: text.replace("Pump", "Pompa")):
                    result = translate_file(source, "en", "pl", "test", folder / "memory.sqlite",
                                            lambda _: None, lambda: False, model_digest="test-model")
                write_office(source, output, result.segments, result.office_digest)
                with ZipFile(source) as original, ZipFile(output) as modified:
                    self.assertEqual(original.namelist(), modified.namelist())
                    self.assertEqual([name for name in original.namelist() if original.read(name) != modified.read(name)],
                                     [changed_part])
                with self.assertRaisesRegex(ValueError, "inną ścieżkę"):
                    write_office(source, source, result.segments, fingerprint(source))
                with self.assertRaisesRegex(ValueError, "zmienił się"):
                    write_office(source, output, result.segments, "old")
            verify_outputs(folder)
