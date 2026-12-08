"""Regression cases for technical terminology, review and portable exports."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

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

    def test_mils_degrees_torque_and_specification_codes(self):
        for source, output in (
            ("5.25 mils", "5.25 cala"), ("120°", '120"'),
            ("104 ft-lbs", "104 ft"), ("Sa 2½", "Sa 2%"),
        ):
            with self.subTest(source=source):
                self.assertTrue(findings(source, output, "en", "pl"))
        self.assertFalse(findings("125 microns", "125 µm", "en", "pl"))
        self.assertFalse(findings("95 ft-lbs", "95 funtów-stop", "en", "pl"))
        self.assertEqual(engine.repair_mils("5.25 mils", "5.25 cala"), "5.25 mils")
        self.assertEqual(engine.repair_mils('5.25 mils, 5.25"', "5.25 cala"), "5.25 cala")

    def test_grounded_coating_repairs_and_ambiguous_finish(self):
        source = "Dry film thickness: 5.25 mils. Appearance: (Gloss)."
        with patch.object(engine, "translate_segment", return_value="Grubość filmu: 5,25 cala. Wygląd: (Matowy)."):
            translated, notes = engine.translate_checked(source, "en", "pl", "test", retry=False)
        self.assertIn("grubość suchej powłoki: 5.25 mils", translated)
        self.assertIn("(połysk)", translated)
        self.assertFalse(notes)
        self.assertEqual(engine.repair_coating_terms(
            "Use zinc-rich primers.", "Użyj farb na bazie miedzi.", "en", "pl"
        ), "Użyj gruntów wysokocynkowych.")
        self.assertEqual(engine.repair_coating_terms(
            "Paint finish (Flat) and (Gloss)", "(Mat) i (Mat)", "en", "pl"
        ), "(Mat) i (Mat)")
        self.assertTrue(findings('1 1/4" clamping bolts', '11/4" śruby mocujące', "en", "pl"))

    def test_wrapped_terms_and_mpi_table_labels(self):
        source = "For zinc-rich\nprimers on steel, check the specification."
        glossary = engine.coating_terms("en", "pl", ())
        self.assertIn(("zinc-rich primers", "grunty wysokocynkowe"), engine.relevant_terms(source, glossary))
        self.assertEqual(engine.repair_coating_terms(
            source, "W przypadku primerów na bazie miedzi na stali sprawdź specyfikację.", "en", "pl"
        ), "W przypadku gruntów wysokocynkowych na stali sprawdź specyfikację.")

        source = (
            "MPI EXT 5.1R-G5 MPI REX 5.1R-G5    212 microns\n"
            "(Semigloss)          (Semigloss)\n"
            "MPI EXT 5.1R-G6 MPI REX 5.1R-G6    212 microns\n"
            "(Gloss)              (Gloss)"
        )
        candidate = (
            "MPI EXT 5.1R-G5 MPI REX 5.1R-G5    212 mikronów\n"
            "(Matowy)          (Matowy)\n"
            "MPI EXT 5.1R-G6 MPI REX 5.1R-G6    212 mikronów\n"
            "(Matowy)          (Matowy)"
        )
        reviewed = engine.repair_coating_terms(source, candidate, "en", "pl")
        self.assertIn("(półpołysk)          (półpołysk)", reviewed)
        self.assertIn("(połysk)          (połysk)", reviewed)
        self.assertEqual(engine.repair_coating_terms(
            "Do not overtighten.", "NIE PRZEKRĘCAJ.", "en", "pl"
        ), "nie dokręcać nadmiernie.")

    def test_rotated_pdf_text_and_drawing_annotation_order(self):
        from reportlab.pdfgen.canvas import Canvas

        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder) / "drawing.pdf"
            drawing = Canvas(str(pdf))
            drawing.drawString(55, 650, "For clamping bolts tighten to 104 ft-lbs.")
            drawing.saveState()
            drawing.translate(300, 400)
            drawing.rotate(90)
            drawing.drawString(0, 0, "DO NOT PAINT THE SEALING FACE")
            drawing.restoreState()
            drawing.save()
            for mode in (False, True):
                text = engine.read_document(pdf, drawing=mode)[0]
                self.assertIn("104 ft-lbs", text)
                self.assertIn("DO NOT PAINT THE SEALING FACE", text)

    def test_content_error_is_local_and_later_text_is_translated(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.txt"
            line = "Damaged input " * 119
            source.write_text(line + "\nGood entry after the failed fragment.", encoding="utf-8")

            def translate(text, *_):
                if "Damaged" in text:
                    raise HTTPError("http://localhost", 500, "repeat", {}, None)
                return "Poprawny wpis po błędzie."

            with patch.object(engine, "translate_segment", side_effect=translate):
                result = engine.translate_file(source, "en", "pl", "test", root / "db.sqlite",
                                               lambda _: None, lambda: False, model_digest="test-model")
        self.assertTrue(result.segments[0].failed)
        self.assertEqual(result.segments[0].translation, "")
        self.assertEqual(result.segments[-1].translation, "Poprawny wpis po błędzie.")
        self.assertFalse(result.segments[-1].failed)

    def test_removing_decorative_lines_and_split_recovery(self):
        text = "Primer and surface preparation. " * 32 + "\n" + "*" * 70
        def content_model(content, *_):
            if len(content) > 500:
                raise HTTPError("http://localhost", 500, "repeat", {}, None)
            self.assertNotIn("********", content)
            return "Grunt i przygotowanie podłoża."
        with patch.object(engine, "translate_segment", side_effect=content_model):
            value, notes, failed = engine.translate_with_recovery(text, "en", "pl", "test", (), False)
        self.assertFalse(failed)
        self.assertIn("Grunt i przygotowanie podłoża.", value)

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

    def test_parallel_translation_preserves_order_and_reuses_flagged_results(self):
        first = "The nominal width is 12.5 mm."
        second = "Install the pump before inspection."
        originals = [first, second, first]
        replies = {first: "Szerokość nominalna wynosi 12.0 mm.", second: "Zamontuj pompę przed kontrolą."}
        both_started = threading.Barrier(2)
        second_finished = threading.Event()
        completion_order = []

        def inference(text, *_):
            both_started.wait(timeout=5)
            if text == first:
                self.assertTrue(second_finished.wait(timeout=5))
            completion_order.append(text)
            if text == second:
                second_finished.set()
            return replies[text]

        with tempfile.TemporaryDirectory() as folder, patch.object(engine, "read_document", return_value=originals):
            root = Path(folder)
            args = (root / "spec.txt", "en", "pl", "translategemma:4b", root / "memory.sqlite",
                    lambda _: None, lambda: False)
            with patch.object(engine, "translate_segment", side_effect=inference) as model:
                result = engine.translate_file(*args, model_digest="weights", retry=False, parallelism=2)
                self.assertEqual(model.call_count, 2)
            self.assertEqual(completion_order, [second, first])
            self.assertEqual([item.original for item in result.segments], originals)
            self.assertTrue(result.segments[0].notes)
            self.assertEqual(result.segments[0].notes, result.segments[2].notes)
            with patch.object(engine, "translate_segment") as model:
                repeated = engine.translate_file(*args, model_digest="weights", retry=False, parallelism=2)
                model.assert_not_called()
            self.assertEqual(repeated.hits, 3)
            self.assertEqual(repeated.segments, result.segments)
            self.assertFalse(any(item.approved for item in repeated.segments))
            with patch.object(engine, "translate_segment", side_effect=lambda text, *_: replies[text]) as model:
                engine.translate_file(*args, model_digest="weights", retry=False, parallelism=2, use_memory=False)
                self.assertEqual(model.call_count, 2)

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
