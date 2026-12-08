"""Local document extraction, translation and technical-value checks."""
import hashlib
import json
import os
import re
import textwrap
import sqlite3
import shutil
import subprocess
import tempfile
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from pypdf import PdfReader

from office import TYPES, fingerprint, read_office
from quality import (LANGUAGES, MEASURE, OCR_REVIEW, OCR_SYMBOLS, checks, coating_terms, findings, instruction_retry, protect_terms, relevant_terms, repair_coating_terms, repair_mils,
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
    failed: bool = False
    source_notes: tuple = ()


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


@dataclass(frozen=True)
class DocumentProgress:
    stage: str
    completed: int = 0
    total: int = 0
    position: int = 0
    preview: str = ""


def request(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(LOCAL + route, data, {"Content-Type": "application/json"})
    with CLIENT.open(request, timeout=300 if data else 5) as response:
        return json.load(response)


def read_pdf_page(page, drawing):
    horizontal = (page.extract_text(orientations=(0,)) if drawing
                  else page.extract_text(extraction_mode="layout"))
    rotated = page.extract_text(orientations=(90, 180, 270))
    return "\n\n".join(part.strip() for part in (horizontal, rotated) if part and part.strip())


def read_document(path, drawing=False, *, on_page=None, cancelled=None):
    if path.suffix.lower() == ".txt":
        return [path.read_text(encoding="utf-8-sig")]
    if path.suffix.lower() in TYPES:
        return read_office(path)
    if path.suffix.lower() == ".pdf":
        document = PdfReader(path).pages
        total = len(document)
        pages = []
        if on_page:
            on_page(0, total)
        for page in document:
            if cancelled and cancelled():
                break
            pages.append(read_pdf_page(page, drawing))
            if on_page:
                on_page(len(pages), total)
        return pages
    raise ValueError("Obsługiwane formaty to PDF, TXT, DOCX i XLSX.")


def read_scan_pages(path, pages, source, progress, cancelled, source_notes=None, *, on_progress=None):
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
        scans = [index for index, text in enumerate(pages) if not text.strip()]
        for completed, index in enumerate(scans):
            if cancelled():
                break
            progress(f"OCR · strona {index + 1}")
            if on_progress:
                on_progress(DocumentProgress("ocr", completed, len(scans), index + 1))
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
                progress(f"OCR · strona {index + 1} · błąd rozpoznawania")
            else:
                pages[index] = result.stdout
                if source_notes is not None and result.stdout.strip():
                    notes = [OCR_REVIEW]
                    if OCR_SYMBOLS.search(result.stdout):
                        notes.append("OCR wykrył podejrzany symbol obok wymiaru lub stopnia przygotowania.")
                    source_notes[index + 1] = tuple(notes)
            if on_progress:
                on_progress(DocumentProgress("ocr", completed + 1, len(scans), index + 1))
    return pages


def segments(page, limit=1600):
    # Keep page order and limit request size without cutting words in half.
    chunks = []
    lines = []
    size = 0
    for line in page.strip().splitlines():
        if len(line) > limit:
            if lines:
                chunks.append("\n".join(lines))
                lines, size = [], 0
            chunks.extend(textwrap.wrap(line, width=limit, replace_whitespace=False))
            continue
        if lines and size + len(line) > limit:
            chunks.append("\n".join(lines))
            lines, size = [], 0
        lines.append(line)
        size += len(line) + 1
    if lines:
        chunks.append("\n".join(lines))
    return chunks


def clean_model_input(text):
    text = re.sub(r"(?m)^[ \t]*([*=_~])\1{7,}[ \t]*$", "", text)
    text = re.sub(r"[ \t]{5,}", "    ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class InvalidTranslation(ValueError):
    pass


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
        raise InvalidTranslation("Model zwrócił pustą lub uciętą odpowiedź.")
    return translated


def translate_checked(text, source, target, model, terms=(), retry=True, initial=None):
    exact = next((preferred for original, preferred in terms if text.strip().casefold() == original), None)
    if exact is not None:
        return exact, findings(text, exact, source, target, terms)
    cleaned = clean_model_input(text)
    if not cleaned:
        return text, ()
    # Copy isolated dimensions and identifiers without asking the model to rewrite them.
    if not re.search(r"[^\W\d_]", re.sub(MEASURE, "", cleaned)) and not terms:
        return cleaned, ()
    if initial is None:
        initial = translate_segment(cleaned, source, target, model, terms)
    candidate = restore_numeric_notation(text, repair_mils(text, initial))
    candidate = repair_coating_terms(text, candidate, source, target)
    notes = findings(text, candidate, source, target, terms)
    if not notes or not retry:
        return candidate, notes
    revised = instruction_retry(cleaned, source, notes)
    value_issue = checks(text, candidate)
    needed_terms = terms if any("ze słownika" in note for note in notes) else ()
    comparable_units = {m[0].strip() for m in MEASURE.finditer(text)}
    protect_values = bool(value_issue and comparable_units.intersection(value_issue[0]))
    protected, markers = protect_terms(revised, needed_terms, measurements=protect_values)
    if protected == cleaned and model.split(":")[0] == "translategemma":
        return candidate, notes
    try:
        retry_text = translate_segment(protected, source, target, model, terms, notes)
        restored = restore_terms(retry_text, markers)
        if restored is None:
            return candidate, notes
        alternative = restore_numeric_notation(text, repair_mils(text, restored))
        alternative = repair_coating_terms(text, alternative, source, target)
    except (OSError, ValueError):
        return candidate, notes
    alternative_notes = findings(text, alternative, source, target, terms)
    if (value_issue and not checks(text, alternative)) or set(alternative_notes) < set(notes):
        return alternative, alternative_notes
    return candidate, notes


def translate_with_recovery(text, source, target, model, terms, retry):
    try:
        translated, notes = translate_checked(text, source, target, model, terms, retry)
        return translated, notes, False
    except HTTPError as error:
        if error.code not in (408, 422, 429, 500, 502, 503, 504):
            raise
        detail = f"HTTP {error.code}"
        splittable = error.code in (422, 500)
    except InvalidTranslation as error:
        detail, splittable = str(error), True
    except (TimeoutError, URLError) as error:
        detail, splittable = str(error), False
    units = segments(clean_model_input(text), limit=500) if splittable else []
    if len(units) > 1:
        translated, notes = [], []
        try:
            for unit in units:
                value, warnings = translate_checked(unit, source, target, model, relevant_terms(unit, terms), retry)
                translated.append(value)
                notes.extend(warnings)
        except (OSError, InvalidTranslation):
            pass
        else:
            result = "\n".join(translated)
            return result, tuple(dict.fromkeys(notes + list(findings(text, result, source, target, terms)))), False
    return "", (f"Brak tłumaczenia fragmentu · {detail}.",), True


def memory_connection(database):
    database.parent.mkdir(parents=True, exist_ok=True)
    cache = sqlite3.connect(database)
    cache.execute("CREATE TABLE IF NOT EXISTS translations (key TEXT PRIMARY KEY, text TEXT NOT NULL)")
    cache.execute("""CREATE TABLE IF NOT EXISTS translation_candidates (
        key TEXT PRIMARY KEY, text TEXT NOT NULL, notes TEXT NOT NULL
    )""")
    cache.execute("""CREATE TABLE IF NOT EXISTS approved (
        source_language TEXT, target_language TEXT, original TEXT, translation TEXT,
        PRIMARY KEY (source_language, target_language, original)
    )""")
    return cache


def approve(database, source, target, original, translation):
    with closing(memory_connection(database)) as cache, cache:
        cache.execute("INSERT OR REPLACE INTO approved VALUES (?, ?, ?, ?)",
                      (source, target, original, translation))


def remembered_translation(cache, key):
    saved = cache.execute("SELECT text, notes FROM translation_candidates WHERE key = ?", (key,)).fetchone()
    if saved:
        return saved[0], tuple(json.loads(saved[1]))
    legacy = cache.execute("SELECT text FROM translations WHERE key = ?", (key,)).fetchone()
    return (legacy[0], ()) if legacy else None


def translate_file(path, source, target, model, database, progress, cancelled,
                   model_digest=None, ocr=False, glossary=(), retry=True, drawing=False, *,
                   on_progress=None, on_segment=None, parallelism=1, use_memory=True):
    if source == target or source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError("Wybierz dwa różne języki.")
    if model.endswith(":cloud"):
        raise ValueError("Wybierz model z wagami zapisanymi lokalnie.")
    started = time.monotonic()
    progress("Odczyt dokumentu")

    def report_page(completed, total):
        if on_progress:
            on_progress(DocumentProgress("read", completed, total))

    report_page(0, 0)
    office_digest = fingerprint(path) if path.suffix.lower() in TYPES else None
    pages = read_document(path, drawing=drawing, on_page=report_page, cancelled=cancelled)
    if cancelled():
        return None
    if office_digest and fingerprint(path) != office_digest:
        raise ValueError("Dokument zmienił się podczas odczytu.")
    read_time = time.monotonic() - started
    started = time.monotonic()
    source_notes = {}
    if ocr and path.suffix.lower() == ".pdf" and any(not page.strip() for page in pages):
        pages = read_scan_pages(path, pages, source, progress, cancelled, source_notes, on_progress=on_progress)
    ocr_time = time.monotonic() - started
    if cancelled():
        return None
    missing = [i for i, page in enumerate(pages, 1) if not page.strip()]
    if len(missing) == len(pages):
        if path.suffix.lower() in TYPES:
            raise ValueError("Plik Office nie zawiera prostych akapitów ani tekstowych komórek do tłumaczenia.")
        if path.suffix.lower() == ".pdf":
            if ocr:
                raise ValueError("Nie udało się odczytać tekstu z PDF. Sprawdź jakość skanu i język dokumentu.")
            raise ValueError("Dokument nie ma warstwy tekstowej. Włącz OCR skanów i ponów tłumaczenie.")
        raise ValueError("Dokument nie zawiera tekstu do tłumaczenia.")
    if model_digest is None:
        models = request("/api/tags").get("models", [])
        model_digest = next((item.get("digest") for item in models if item["name"] == model and not item.get("remote_host")), None)
    glossary = coating_terms(source, target, glossary)
    chunks = [(page, text) for page, content in enumerate(pages, 1)
              for text in segments(content, limit=850 if drawing else 1600)
              if clean_model_input(text)]
    if not chunks:
        raise ValueError("Nie znaleziono tekstu do tłumaczenia.")
    result = TranslationResult([], missing, read_time, ocr_time, 0, 0, source, target, glossary, office_digest)
    started = time.monotonic()
    location = "strona" if path.suffix.lower() == ".pdf" else "pozycja"
    width = 2 if parallelism > 1 and len(chunks) > 1 else 1
    reusable = {}
    with closing(memory_connection(database)) as cache, cache, ExitStack() as stack:
        pool = ThreadPoolExecutor(max_workers=width) if width > 1 else None
        if pool:
            stack.callback(pool.shutdown, cancel_futures=True)
        for offset in range(0, len(chunks), width):
            if cancelled():
                return None
            batch = []
            jobs = {}
            for page, text in chunks[offset:offset + width]:
                terms = relevant_terms(text, glossary)
                approval = cache.execute(
                    "SELECT translation FROM approved WHERE source_language = ? AND target_language = ? AND original = ?",
                    (source, target, text),
                ).fetchone()
                key = hashlib.sha256(json.dumps(
                    [6, model, model_digest, source, target, text, terms, retry], ensure_ascii=False
                ).encode("utf-8")).hexdigest()
                saved = reusable.get(key)
                if saved is None and use_memory and model_digest and not approval:
                    saved = remembered_translation(cache, key)
                if pool and not approval and saved is None and key not in jobs:
                    jobs[key] = pool.submit(translate_with_recovery, text, source, target, model, terms, retry)
                batch.append((page, text, terms, approval, key, saved))

            for index, (page, text, terms, approval, key, saved) in enumerate(batch, offset + 1):
                if cancelled():
                    return None
                progress(f"Tłumaczenie {index}/{len(chunks)} · {location} {page}")
                if on_progress:
                    on_progress(DocumentProgress("translate", index - 1, len(chunks), page, text if index == 1 else ""))
                cached = saved or reusable.get(key)
                failed = False
                if approval:
                    translated = approval[0]
                    notes = findings(text, translated, source, target, terms)
                    result.hits += 1
                elif cached:
                    translated, notes = cached
                    notes = tuple(dict.fromkeys(notes + findings(text, translated, source, target, terms)))
                    result.hits += 1
                else:
                    job = jobs.pop(key, None)
                    translated, notes, failed = (job.result() if job else
                                                 translate_with_recovery(text, source, target, model, terms, retry))
                    if not failed:
                        reusable[key] = (translated, notes)
                        if model_digest:
                            cache.execute("INSERT OR REPLACE INTO translation_candidates VALUES (?, ?, ?)",
                                          (key, translated, json.dumps(notes, ensure_ascii=False)))
                            cache.commit()
                warnings = source_notes.get(page, ())
                item = Segment(page, text, translated, warnings + notes, bool(approval), failed, warnings)
                result.segments.append(item)
                if on_segment:
                    on_segment(item)
                if on_progress:
                    on_progress(DocumentProgress("translate", index, len(chunks), page))
    if cancelled():
        return None
    result.translation_seconds = time.monotonic() - started
    return result
