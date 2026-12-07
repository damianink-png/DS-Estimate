"""Audit the released DS Lingua engine on real painting specifications."""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader, PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "technical-translator"))
import engine

MODEL = "translategemma:4b"
DIGEST = "c49d986b0764f5881c476eb21435bb62b7abc62347aab3d4a6071e811be510a1"
SOURCE_DIGEST = "ee1c403856b2f92036dfa362331783e26803912a981b630f00c34164e7460edb"


def excerpt(source, target, first, last):
    doc = PdfReader(source)
    with PdfWriter() as writer:
        for index in range(first - 1, last):
            writer.add_page(doc.pages[index])
        writer.write(target)


def evaluate(source, database, first, label, drawing=False):
    started = time.monotonic()
    report = {"label": label, "first_source_page": first, "segments": []}
    try:
        result = engine.translate_file(
            source, "en", "pl", MODEL, database,
            lambda message: print(f"{label} · {message}", flush=True),
            lambda: False, model_digest=DIGEST, ocr=True, drawing=drawing,
        )
        report.update(
            read_seconds=result.read_seconds, ocr_seconds=result.ocr_seconds,
            translation_seconds=result.translation_seconds, hits=result.hits,
            missing=[first + page - 1 for page in result.missing],
        )
        for item in result.segments:
            report["segments"].append({
                "page": first + item.page - 1,
                "original": item.original, "translation": item.translation,
                "notes": item.notes, "failed": item.failed,
                "technical_values_changed": any(note.startswith("Wartości") for note in item.notes),
            })
    except (OSError, ValueError, RuntimeError) as error:
        report["error"] = str(error)
        print(f"{label} · failure: {error}", file=sys.stderr, flush=True)
    report["wall_seconds"] = round(time.monotonic() - started, 2)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--first", type=int, default=9)
    parser.add_argument("--last", type=int, default=68)
    parser.add_argument("--drawing", action="store_true")
    parser.add_argument("--sha256", default=SOURCE_DIGEST)
    parser.add_argument("--recover", action="store_true", help="Audit individual pages after a document-level failure")
    args = parser.parse_args()
    engine.LOCAL = "http://" + os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
    tags = engine.request("/api/tags")["models"]
    if not any(row["name"] == MODEL and row["digest"] == DIGEST for row in tags):
        raise SystemExit("Expected released TranslateGemma weights are unavailable")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if (not args.drawing or args.sha256 != SOURCE_DIGEST) and hashlib.sha256(args.source.read_bytes()).hexdigest() != args.sha256:
        raise SystemExit("The upstream UFGS PDF has changed")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        test_pdf = root / "case.pdf"
        if args.drawing:
            report = evaluate(args.source, root / "memory.sqlite", 1, "drawing", drawing=True)
        else:
            excerpt(args.source, test_pdf, args.first, args.last)
            report = evaluate(test_pdf, root / "memory.sqlite", args.first, f"{args.first}–{args.last}")
            if report.get("error") and args.recover:
                report["recovery"] = []
                for number in range(args.first, args.last + 1):
                    excerpt(args.source, test_pdf, number, number)
                    report["recovery"].append(evaluate(
                        test_pdf, root / "memory.sqlite", number, f"source page {number}"
                    ))
                    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Result: {len(report['segments'])} fragments in {report['wall_seconds']:.2f} s", flush=True)


if __name__ == "__main__":
    main()
