"""Local document extraction, translation and technical-value checks."""
import hashlib
import json
import os
import re
import sqlite3
import shutil
import subprocess
import tempfile
import sys
import time
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from pypdf import PdfReader

LANGUAGES = {"pl": "Polish", "en": "English", "de": "German"}
LOCAL = "http://127.0.0.1:11434"
CLIENT = build_opener(ProxyHandler({}))
VALUES = re.compile(
    r"\b(?:ISO|EN|DIN)\s+(?:(?:ISO|EN)\s+)?\d+(?:[-:]\d+)*"
    r"|\b[A-Z]{1,6}\d{2,}[A-Z0-9-]*\b"
    r"|[⌀Ø±+−-]?\d+(?:[.,]\d+)*(?:[ \u00a0]*(?:MPa|kPa|Pa|mm|cm|kg|kN|Hz|rpm|bar|°C|kW|Nm|N·m|m|N|W|V|A|%)(?!\w))?"
)


def request(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(LOCAL + route, data, {"Content-Type": "application/json"})
    with CLIENT.open(request, timeout=300 if data else 5) as response:
        return json.load(response)


def read_document(path):
    if path.suffix.lower() == ".txt":
        return [path.read_text(encoding="utf-8-sig")]
    if path.suffix.lower() == ".pdf":
        return [page.extract_text(extraction_mode="layout") or "" for page in PdfReader(path).pages]
    raise ValueError("Obsługiwane formaty to PDF i TXT.")


def read_scan_pages(path, pages, source, progress, cancelled):
    root = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    bundled = root / "tesseract" / "tesseract.exe"
    executable = str(bundled) if bundled.is_file() else shutil.which("tesseract")
    if not executable:
        return pages
    env = {**os.environ, "TESSDATA_PREFIX": str(bundled.parent / "tessdata")} if bundled.is_file() else None
    import pypdfium2

    language = {"en": "eng", "pl": "pol", "de": "deu"}[source]
    with pypdfium2.PdfDocument(path) as document, tempfile.TemporaryDirectory() as folder:
        image = Path(folder) / "page.png"
        for index, text in enumerate(pages):
            if cancelled():
                break
            if text.strip():
                continue
            progress(f"OCR · strona {index + 1}")
            page = document[index]
            try:
                bitmap = page.render(scale=3)
                try:
                    bitmap.to_pil().save(image)
                finally:
                    bitmap.close()
            finally:
                page.close()
            result = subprocess.run(
                [executable, str(image), "stdout", "-l", language],
                capture_output=True, encoding="utf-8", errors="replace", timeout=120, env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode:
                raise ValueError(f"OCR strony {index + 1}: {result.stderr.strip()}")
            pages[index] = result.stdout
    return pages


def segments(page):
    # Keep page order and limit request size without cutting words in half.
    chunks = []
    lines = []
    size = 0
    for line in page.strip().splitlines():
        if lines and size + len(line) > 1600:
            chunks.append("\n".join(lines))
            lines, size = [], 0
        lines.append(line)
        size += len(line) + 1
    if lines:
        chunks.append("\n".join(lines))
    return chunks


def translate_segment(text, source, target, model):
    if model.split(":")[0] == "translategemma":
        prompt = (
            f"You are a professional {LANGUAGES[source]} ({source}) to {LANGUAGES[target]} ({target}) translator. "
            f"Your goal is to accurately convey the meaning and nuances of the original {LANGUAGES[source]} text "
            f"while adhering to {LANGUAGES[target]} grammar, vocabulary, and cultural sensitivities.\n"
            f"Produce only the {LANGUAGES[target]} translation, without any additional explanations or commentary. "
            f"Please translate the following {LANGUAGES[source]} text into {LANGUAGES[target]}:\n\n\n{text}"
        )
    else:
        prompt = (
            f"Translate the text below from {LANGUAGES[source]} into {LANGUAGES[target]}. "
            "Return only the translation. Preserve technical instructions, numeric values, "
            f"units, tolerances, material and standards identifiers.\n\n{text}"
        )
    result = request("/api/chat", {
        "model": model, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "keep_alive": "10m", "options": {"temperature": 0},
    })
    translated = result["message"]["content"].strip()
    if not translated or result.get("done_reason") == "length":
        raise ValueError("Model zwrócił pustą lub uciętą odpowiedź.")
    return translated


def restore_numeric_notation(source, translated):
    originals = VALUES.findall(source)
    matches = list(VALUES.finditer(translated))

    def equivalent(value):
        return re.sub(r"\s+", "", value).replace(",", ".").replace("−", "-")

    if list(map(equivalent, originals)) != [equivalent(match[0]) for match in matches]:
        return translated
    for original, match in reversed(list(zip(originals, matches, strict=True))):
        translated = translated[:match.start()] + original + translated[match.end():]
    return translated


def checks(source, target):
    expected = VALUES.findall(source)
    actual = VALUES.findall(target)
    return (expected, actual) if expected != actual else None


def translate_file(path, source, target, model, database, progress, cancelled, model_digest=None, ocr=False):
    if source == target or source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError("Wybierz dwa różne języki.")
    started = time.monotonic()
    progress("Odczyt dokumentu")
    pages = read_document(path)
    read_time = time.monotonic() - started
    started = time.monotonic()
    if ocr and path.suffix.lower() == ".pdf" and any(not page.strip() for page in pages):
        pages = read_scan_pages(path, pages, source, progress, cancelled)
    ocr_time = time.monotonic() - started
    if cancelled():
        return None
    missing = [i for i, page in enumerate(pages, 1) if not page.strip()]
    if len(missing) == len(pages):
        raise ValueError("Dokument nie ma warstwy tekstowej. Skan wymaga OCR.")
    if model.endswith(":cloud"):
        raise ValueError("Wybierz model z wagami zapisanymi lokalnie.")
    if model_digest is None:
        models = request("/api/tags").get("models", [])
        model_digest = next((item.get("digest") for item in models if item["name"] == model), None)
    pairs = []
    hits = 0
    count = sum(len(segments(page)) for page in pages)
    started = time.monotonic()
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as cache:
        cache.execute("CREATE TABLE IF NOT EXISTS translations (key TEXT PRIMARY KEY, text TEXT NOT NULL)")
        done = 0
        for number, page in enumerate(pages, 1):
            for text in segments(page):
                if cancelled():
                    return None
                progress(f"Tłumaczenie {done + 1}/{count} · strona {number}")
                key = hashlib.sha256(json.dumps(
                    [2, model_digest, source, target, text], ensure_ascii=False
                ).encode("utf-8")).hexdigest()
                row = cache.execute("SELECT text FROM translations WHERE key = ?", (key,)).fetchone() if model_digest else None
                if row:
                    translated = row[0]
                    hits += 1
                else:
                    translated = restore_numeric_notation(
                        text, translate_segment(text, source, target, model)
                    )
                    if model_digest and not checks(text, translated):
                        cache.execute("INSERT OR REPLACE INTO translations VALUES (?, ?)", (key, translated))
                        cache.commit()
                pairs.append((number, text, translated, checks(text, translated)))
                done += 1
    if cancelled():
        return None
    return pairs, missing, read_time, ocr_time, time.monotonic() - started, hits
