"""Local document extraction, translation and technical-value checks."""
import hashlib
import json
import os
import textwrap
import sqlite3
import shutil
import subprocess
import tempfile
import sys
import time
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from pypdf import PdfReader

from office import TYPES, fingerprint, read_office
from quality import (LANGUAGES, findings, instruction_retry, protect_terms, relevant_terms,
                     restore_numeric_notation, restore_terms)

LOCAL = "http://127.0.0.1:11434"
CLIENT = build_opener(ProxyHandler({}))


@dataclass
class Segment:
    page: int
    original: str
    translation: str
    notes: tuple
    approved: bool = False


@dataclass
class TranslationResult:
    segments: list
    missing: list
    read_seconds: float
    ocr_seconds: float
    translation_seconds: float
    hits: int
    source: str
    target: str
    glossary: tuple = field(default_factory=tuple)
    office_digest: str | None = None


def request(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(LOCAL + route, data, {"Content-Type": "application/json"})
    with CLIENT.open(request, timeout=300 if data else 5) as response:
        return json.load(response)


def read_document(path):
    if path.suffix.lower() == ".txt":
        return [path.read_text(encoding="utf-8-sig")]
    if path.suffix.lower() in TYPES:
        return read_office(path)
    if path.suffix.lower() == ".pdf":
        return [page.extract_text(extraction_mode="layout") or "" for page in PdfReader(path).pages]
    raise ValueError("Obsługiwane formaty to PDF, TXT, DOCX i XLSX.")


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
        if len(line) > 1600:
            if lines:
                chunks.append("\n".join(lines))
                lines, size = [], 0
            chunks.extend(textwrap.wrap(line, width=1600, replace_whitespace=False))
            continue
        if lines and size + len(line) > 1600:
            chunks.append("\n".join(lines))
            lines, size = [], 0
        lines.append(line)
        size += len(line) + 1
    if lines:
        chunks.append("\n".join(lines))
    return chunks


def translate_segment(text, source, target, model, terms=(), notes=()):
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
            "units, tolerances, material and standards identifiers. A maintenance instruction "
            "to replace a physical part means removing it and fitting another part.\n"
            + ("Terminology: " + json.dumps(terms, ensure_ascii=False) + "\n" if terms else "")
            + ("Check especially: " + " ".join(notes) + "\n" if notes else "")
            + f"\n{text}"
        )
    result = request("/api/chat", {
        "model": model, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "keep_alive": "10m",
        "options": {"temperature": 0, "num_predict": max(128, min(2048, len(text) * 2))},
        **({"think": False} if model.split(":")[0] == "qwen3" else {}),
    })
    translated = result["message"]["content"].strip()
    if not translated or result.get("done_reason") == "length":
        raise ValueError("Model zwrócił pustą lub uciętą odpowiedź.")
    return translated


def translate_checked(text, source, target, model, terms=(), retry=True, initial=None):
    exact = next((preferred for original, preferred in terms if text.strip().casefold() == original), None)
    if exact is not None:
        return exact, findings(text, exact, source, target, terms)
    if initial is None:
        initial = translate_segment(text, source, target, model, terms)
    candidate = restore_numeric_notation(text, initial)
    notes = findings(text, candidate, source, target, terms)
    if not notes or not retry:
        return candidate, notes
    revised = instruction_retry(text, source, notes)
    protected, markers = protect_terms(revised, terms) if any("ze słownika" in note for note in notes) else (revised, {})
    if protected == text and model.split(":")[0] == "translategemma":
        return candidate, notes
    try:
        retry_text = translate_segment(protected, source, target, model, terms, notes)
        restored = restore_terms(retry_text, markers)
        if restored is None:
            return candidate, notes
        alternative = restore_numeric_notation(text, restored)
    except (OSError, ValueError):
        return candidate, notes
    alternative_notes = findings(text, alternative, source, target, terms)
    if set(alternative_notes) < set(notes):
        return alternative, alternative_notes
    return candidate, notes


def memory_connection(database):
    database.parent.mkdir(parents=True, exist_ok=True)
    cache = sqlite3.connect(database)
    cache.execute("CREATE TABLE IF NOT EXISTS translations (key TEXT PRIMARY KEY, text TEXT NOT NULL)")
    cache.execute("""CREATE TABLE IF NOT EXISTS approved (
        source_language TEXT, target_language TEXT, original TEXT, translation TEXT,
        PRIMARY KEY (source_language, target_language, original)
    )""")
    return cache


def approve(database, source, target, original, translation):
    with closing(memory_connection(database)) as cache, cache:
        cache.execute("INSERT OR REPLACE INTO approved VALUES (?, ?, ?, ?)",
                      (source, target, original, translation))


def translate_file(path, source, target, model, database, progress, cancelled,
                   model_digest=None, ocr=False, glossary=(), retry=True):
    if source == target or source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError("Wybierz dwa różne języki.")
    if model.endswith(":cloud"):
        raise ValueError("Wybierz model z wagami zapisanymi lokalnie.")
    started = time.monotonic()
    progress("Odczyt dokumentu")
    office_digest = fingerprint(path) if path.suffix.lower() in TYPES else None
    pages = read_document(path)
    if office_digest and fingerprint(path) != office_digest:
        raise ValueError("Dokument zmienił się podczas odczytu.")
    read_time = time.monotonic() - started
    started = time.monotonic()
    if ocr and path.suffix.lower() == ".pdf" and any(not page.strip() for page in pages):
        pages = read_scan_pages(path, pages, source, progress, cancelled)
    ocr_time = time.monotonic() - started
    if cancelled():
        return None
    missing = [i for i, page in enumerate(pages, 1) if not page.strip()]
    if len(missing) == len(pages):
        if path.suffix.lower() in TYPES:
            raise ValueError("Plik Office nie zawiera prostych akapitów ani tekstowych komórek do tłumaczenia.")
        raise ValueError("Dokument nie ma warstwy tekstowej. Skan wymaga OCR.")
    if model_digest is None:
        models = request("/api/tags").get("models", [])
        model_digest = next((item.get("digest") for item in models if item["name"] == model and not item.get("remote_host")), None)
    chunks = [(page, text) for page, content in enumerate(pages, 1) for text in segments(content)]
    result = TranslationResult([], missing, read_time, ocr_time, 0, 0, source, target, glossary, office_digest)
    started = time.monotonic()
    with closing(memory_connection(database)) as cache, cache:
        for index, (page, text) in enumerate(chunks, 1):
            if cancelled():
                return None
            location = "strona" if path.suffix.lower() == ".pdf" else "pozycja"
            progress(f"Tłumaczenie {index}/{len(chunks)} · {location} {page}")
            terms = relevant_terms(text, glossary)
            approval = cache.execute(
                "SELECT translation FROM approved WHERE source_language = ? AND target_language = ? AND original = ?",
                (source, target, text),
            ).fetchone()
            key = hashlib.sha256(json.dumps(
                [3, model, model_digest, source, target, text, terms, retry], ensure_ascii=False
            ).encode("utf-8")).hexdigest()
            cached = cache.execute("SELECT text FROM translations WHERE key = ?", (key,)).fetchone() if model_digest else None
            if approval or cached:
                translated = (approval or cached)[0]
                notes = findings(text, translated, source, target, terms)
                result.hits += 1
            else:
                translated, notes = translate_checked(text, source, target, model, terms, retry)
                if model_digest and not notes:
                    cache.execute("INSERT OR REPLACE INTO translations VALUES (?, ?)", (key, translated))
                    cache.commit()
            result.segments.append(Segment(page, text, translated, notes, bool(approval)))
    if cancelled():
        return None
    result.translation_seconds = time.monotonic() - started
    return result
