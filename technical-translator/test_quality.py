"""Regression cases for technical terminology, review and portable exports."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader

import engine
from export import write_pdf, write_report
from quality import findings, instruction_retry, load_glossary, restore_numeric_notation


class QualityTest(unittest.TestCase):
    def test_numeric_notation_and_changed_dimension(self):
        source = "±0.1 mm · ISO 2768 · S355 · M6"
        self.assertEqual(restore_numeric_notation(source, "±0,1 mm · ISO 2768 · S355 · M6"), source)
        self.assertTrue(findings(source, "±0.2 mm · ISO 2768 · S355 · M8", "pl", "en"))

    def test_negation_and_wrong_maintenance_action(self):
        self.assertTrue(findings("Nie uruchamiaj maszyny.", "Start the machine.", "pl", "en"))
        self.assertTrue(findings("Nie uruchamiaj. Odetnij zasilanie.", "Start. Do not disconnect power.", "pl", "en"))
        self.assertTrue(findings("Wymień uszkodzoną pompę.", "Identify the damaged pump.", "pl", "en"))
        self.assertFalse(findings("Wymień uszkodzoną pompę.", "Replace the damaged pump.", "pl", "en"))

    def test_known_bad_action_is_retried_and_enumeration_is_untouched(self):
        with patch.object(engine, "translate_segment", side_effect=[
            "Identify the damaged pump.", "Replace the damaged pump.",
        ]) as model:
            translated, notes = engine.translate_checked(
                "Wymień uszkodzoną pompę.", "pl", "en", "translategemma:4b"
            )
        self.assertEqual(translated, "Replace the damaged pump.")
        self.assertFalse(notes)
        self.assertEqual(model.call_args.args[0], "Zastąp uszkodzoną pompę.")
        checklist = "Wymień rodzaje pomp."
        self.assertEqual(instruction_retry(checklist, "pl", ("wymiana elementu",)), checklist)

    def test_glossary_retry_retains_markers(self):
        terms = (("pompa obiegowa", "circulating pump"),)
        with patch.object(engine, "translate_segment", side_effect=[
            "Check the pump.", "Check the ⟦LINGUA001⟧.",
        ]):
            result, notes = engine.translate_checked(
                "Sprawdź: pompa obiegowa.", "pl", "en", "translategemma:4b", terms
            )
            self.assertEqual(result, "Check the circulating pump.")
            self.assertFalse(notes)
        with patch.object(engine, "translate_segment", return_value="Check the pump."):
            result, notes = engine.translate_checked(
                "Sprawdź: pompa obiegowa.", "pl", "en", "translategemma:4b", terms
            )
            self.assertEqual(result, "Check the pump.")
            self.assertTrue(notes)

    def test_approved_fragment_and_glossary(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            doc = root / "source.txt"
            doc.write_text("Pompa obiegowa", encoding="utf-8")
            glossary = root / "terms.csv"
            glossary.write_text("source_language,target_language,source,target\npl,en,pompa obiegowa,recirculation pump\n", encoding="utf-8")
            terms = load_glossary(glossary, "pl", "en")
            database = root / "memory.sqlite"
            with patch.object(engine, "translate_segment") as model:
                args = (doc, "pl", "en", "translategemma:4b", database, lambda _: None, lambda: False)
                result = engine.translate_file(*args, model_digest="weights", glossary=terms)
                self.assertEqual(result.segments[0].translation, "recirculation pump")
                engine.approve(database, "pl", "en", "Pompa obiegowa", "circulating pump")
                repeated = engine.translate_file(*args, model_digest="weights")
                self.assertTrue(repeated.segments[0].approved)
                self.assertEqual(repeated.segments[0].translation, "circulating pump")
                model.assert_not_called()

    def test_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            result = engine.TranslationResult(
                [engine.Segment(1, "=1+1", "Wał i łożysko < 12.5 mm", ())], [], 0, 0, 0, 0, "en", "pl"
            )
            root = Path(folder)
            write_pdf(root / "output.pdf", result)
            write_report(root / "output.csv", result)
            self.assertIn("Wał i łożysko < 12.5 mm", PdfReader(root / "output.pdf").pages[0].extract_text())
            self.assertIn("'=1+1", (root / "output.csv").read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
